"""Twiggy Genie backend entry point.

`app` is a thin ASGI gateway: /mcp goes to the MCP server (remote, Streamable HTTP, per-user bearer auth),
everything else goes to the FastAPI Commerce API. One public URL serves /api/*, /mcp and the web app.
"""
import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.config import REPO_ROOT, get_settings
from src.database.database import SessionLocal, engine
from src.database.seed import seed
from src.middleware import error_handler
from src.models.models import Base
from src.routes import auth_routes, cart_routes, chat_routes, health_routes, order_routes, restaurant_routes
from src.service import auth_service, simulator

for p in (REPO_ROOT / "mcp_server", Path(__file__).resolve().parents[1].parent / "mcp_server"):
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("twiggy")

from twiggy_mcp.server import build_mcp_asgi  # noqa: E402  (needs the sys.path entry above)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if settings.seed_on_startup:
            log.info("seed: %s", seed(db))
        auth_service.purge_old_eval_users(db)
    finally:
        db.close()
    stop = asyncio.Event()
    task = asyncio.create_task(simulator.run_loop(stop)) if settings.sim_enabled else None
    async with mcp_manager():
        yield
    stop.set()
    if task:
        await task


api = FastAPI(title="Twiggy Commerce API", version="1.0.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json")
origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
api.add_middleware(CORSMiddleware, allow_origins=origins or ["*"], allow_methods=["*"], allow_headers=["*"],
                   allow_credentials=False, expose_headers=["Mcp-Session-Id"])
error_handler.install(api)
for r in (health_routes, auth_routes, restaurant_routes, cart_routes, order_routes, chat_routes):
    api.include_router(r.router)

_dist = REPO_ROOT / "frontend" / "dist"
if settings.serve_frontend and _dist.exists():
    api.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @api.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith(("api/", "mcp")):
            from fastapi import HTTPException
            raise HTTPException(404)
        f = (_dist / path).resolve()
        if path and f.is_file() and _dist in f.parents:
            return FileResponse(f)
        return FileResponse(_dist / "index.html")

app, mcp_manager = build_mcp_asgi(api)
from src.agent import runtime  # noqa: E402

runtime.set_app(app)
