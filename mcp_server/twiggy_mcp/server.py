"""Twiggy MCP server: remote, Streamable HTTP, stateless, authenticated per user by bearer token."""
import asyncio
import json
from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.cors import CORSMiddleware

from twiggy_mcp import api_client
from twiggy_mcp.prompts import ordering
from twiggy_mcp.resources import user_resources
from twiggy_mcp.tools import commerce_tools


def build_mcp() -> FastMCP:
    mcp = FastMCP(
        "Twiggy",
        instructions=("Order food from Twiggy. Tools search restaurants, manage a cart, preview and place orders "
                      "and track them. Always preview_order and get the user's explicit yes before place_order."),
        stateless_http=True,           # no server-side sessions: works behind load balancers and restarts
        json_response=True,
        streamable_http_path="/mcp",
        # The public Host header is the deployment domain; token auth, not DNS-rebinding checks, protects us.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    commerce_tools.register(mcp)
    ordering.register(mcp)
    user_resources.register(mcp)
    return mcp


class Gateway:
    """Routes /mcp to the MCP app (after a bearer check) and everything else to the REST app."""

    def __init__(self, api, mcp_app, authenticate):
        self.api, self.mcp_app, self.authenticate = api, mcp_app, authenticate

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] in ("/mcp", "/mcp/"):
            scope = dict(scope, path="/mcp", raw_path=b"/mcp")
            if scope["method"] != "OPTIONS":
                headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
                auth = headers.get("authorization", "")
                token = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
                if not token or not await asyncio.to_thread(self.authenticate, token):
                    body = json.dumps({"error": {"code": "unauthorized",
                                                 "message": "Send 'Authorization: Bearer <token>'."}}).encode()
                    await send({"type": "http.response.start", "status": 401, "headers": [
                        (b"content-type", b"application/json"), (b"www-authenticate", b"Bearer"),
                        (b"access-control-allow-origin", b"*"), (b"content-length", str(len(body)).encode())]})
                    await send({"type": "http.response.body", "body": body})
                    return
            await self.mcp_app(scope, receive, send)
        else:
            await self.api(scope, receive, send)


def build_mcp_asgi(api):
    from src.database.database import SessionLocal
    from src.repository import user_repository as users

    def authenticate(token: str) -> bool:
        db = SessionLocal()
        try:
            return users.user_for_token(db, token) is not None
        finally:
            db.close()

    api_client.configure(api)
    mcp = build_mcp()
    mcp_app = CORSMiddleware(mcp.streamable_http_app(), allow_origins=["*"], allow_methods=["*"],
                             allow_headers=["*"], expose_headers=["Mcp-Session-Id"])

    @asynccontextmanager
    async def manager():
        async with mcp.session_manager.run():
            yield

    return Gateway(api, mcp_app, authenticate), manager
