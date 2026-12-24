"""Genie talks to Twiggy ONLY through the MCP server, exactly like Claude Desktop or Cursor would.
It loads the tools, the prompts and the resources the server exposes."""
import json
from contextlib import AsyncExitStack

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from src.agent import runtime
from src.config import get_settings

settings = get_settings()


def _simplify(schema):
    """Make a JSON schema friendly to OpenAI-compatible providers (Groq, Gemini, OpenRouter)."""
    if isinstance(schema, list):
        return [_simplify(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    s = {k: _simplify(v) for k, v in schema.items() if k not in ("title", "additionalProperties")}
    if "anyOf" in s:
        non_null = [x for x in s["anyOf"] if x.get("type") != "null"]
        if len(non_null) == 1:
            s.pop("anyOf")
            s.update(non_null[0])
    return s


class MCPConnection:
    def __init__(self, token: str):
        self.token = token
        self._stack = AsyncExitStack()
        self.session: ClientSession | None = None

    async def __aenter__(self):
        headers = {"Authorization": f"Bearer {self.token}"}
        if settings.mcp_internal_url:
            url, factory = settings.mcp_internal_url, None
        else:
            url = "http://twiggy.internal/mcp"

            def factory(headers=None, timeout=None, auth=None):
                return httpx.AsyncClient(transport=httpx.ASGITransport(app=runtime.APP), headers=headers,
                                         timeout=timeout, auth=auth, follow_redirects=True)
        kwargs = {"httpx_client_factory": factory} if factory else {}
        read, write, _ = await self._stack.enter_async_context(
            streamablehttp_client(url, headers=headers, timeout=30, **kwargs))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    async def openai_tools(self) -> list[dict]:
        listed = await self.session.list_tools()
        return [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                                  "parameters": _simplify(t.inputSchema)}} for t in listed.tools]

    async def prompt_text(self, name: str) -> str:
        res = await self.session.get_prompt(name)
        return "\n".join(m.content.text for m in res.messages if getattr(m.content, "text", None))

    async def resource_text(self, uri: str) -> str:
        res = await self.session.read_resource(uri)
        return "\n".join(getattr(c, "text", "") for c in res.contents)

    async def call(self, name: str, args: dict) -> dict:
        """Returns {ok, text, data, error}. Tool errors are data for the model, not exceptions."""
        res = await self.session.call_tool(name, args)
        text = "\n".join(getattr(c, "text", "") for c in res.content)
        if res.isError:
            err = _parse_error(text)
            return {"ok": False, "text": text, "data": None, "error": err}
        data = res.structuredContent
        if data is None:
            try:
                data = json.loads(text)
            except Exception:
                data = None
        return {"ok": True, "text": text, "data": data, "error": None}


def _parse_error(text: str) -> dict:
    start = text.find("{")
    if start >= 0:
        try:
            return json.loads(text[start:text.rfind("}") + 1])
        except Exception:
            pass
    return {"error_code": "tool_error", "message": text[:300]}
