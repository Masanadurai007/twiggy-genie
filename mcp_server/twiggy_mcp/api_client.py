"""HTTP client the MCP tools use to reach the Commerce API.

The MCP server holds no business rules: every tool is a typed wrapper over a REST endpoint, and the
user's own bearer token is forwarded, so the Commerce API alone decides who the caller is and what is allowed.
In a single-process deployment the call goes in-process (ASGI); set COMMERCE_API_URL to call a remote API.
"""
import json
import os

import httpx
from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError

_api_app = None


def configure(api_app) -> None:
    global _api_app
    _api_app = api_app


def bearer_from(ctx: Context) -> str:
    request = ctx.request_context.request
    header = request.headers.get("authorization", "") if request is not None else ""
    if header[:7].lower() != "bearer " or not header[7:].strip():
        raise ToolError(json.dumps({"error_code": "unauthorized", "message": "Missing bearer token."}))
    return header[7:].strip()


def _client(token: str) -> httpx.AsyncClient:
    headers = {"Authorization": f"Bearer {token}"}
    url = os.environ.get("COMMERCE_API_URL", "").rstrip("/")
    if url:
        return httpx.AsyncClient(base_url=url, headers=headers, timeout=30)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=_api_app), base_url="http://twiggy.internal",
                             headers=headers, timeout=30)


async def call(ctx: Context, method: str, path: str, *, params: dict | None = None, body: dict | None = None):
    token = bearer_from(ctx)
    clean = {k: v for k, v in (params or {}).items() if v is not None}
    async with _client(token) as c:
        r = await c.request(method, path, params=clean or None, json=body)
    if r.status_code >= 400:
        try:
            e = r.json()["error"]
        except Exception:
            e = {"code": "http_error", "message": r.text[:200], "details": {}}
        raise ToolError(json.dumps({"error_code": e.get("code"), "message": e.get("message"),
                                    "details": e.get("details", {})}))
    return r.json() if r.content else None
