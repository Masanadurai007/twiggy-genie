"""Holds the ASGI app so the agent can reach /mcp in-process (no network hop, no extra port)."""
APP = None


def set_app(app) -> None:
    global APP
    APP = app
