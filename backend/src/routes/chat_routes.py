import asyncio
import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from src.agent import session_store
from src.agent.agent import GenieAgent
from src.agent.llm import LLMUnavailable, get_llm
from src.config import get_settings
from src.middleware.auth_middleware import bearer_token, current_user
from src.schemas.cart_schema import ChatIn
from src.utils.errors import AppError

router = APIRouter(prefix="/api/chat", tags=["chat"])
settings = get_settings()
_locks: dict[str, asyncio.Lock] = {}
_tasks: set = set()
_agent_override: GenieAgent | None = None   # tests inject a scripted LLM here


def set_agent(agent: GenieAgent | None) -> None:
    global _agent_override
    _agent_override = agent


@router.post("")
async def chat(body: ChatIn, request: Request, user=Depends(current_user)):
    agent = _agent_override
    if agent is None:
        try:
            agent = GenieAgent(get_llm())
        except LLMUnavailable as e:
            raise AppError("llm_not_configured", f"Genie's language model is not configured: {e}", 503)
    lock = _locks.setdefault(user.id, asyncio.Lock())
    if lock.locked():
        raise AppError("turn_in_progress", "Genie is still answering your previous message.", 409)
    token = bearer_token(request)
    queue: asyncio.Queue = asyncio.Queue()

    async def emit(ev: dict):
        await queue.put(ev)

    async def worker():
        # The whole turn (including the MCP connection) lives in this one task, so it finishes and saves
        # its state even if the browser disconnects mid-stream.
        async with lock:
            try:
                await agent.run_turn(user, token, body.message, body.hinglish, emit)
            except Exception as e:  # never leave the stream hanging
                import logging
                logging.getLogger("twiggy.agent").exception("agent turn failed")
                await emit({"type": "error", "code": "agent_error", "message": "Something went wrong on my side."})
                await emit({"type": "done", "stats": {}, "text": ""})
            finally:
                await queue.put(None)

    task = asyncio.create_task(worker())
    _tasks.add(task)                      # keep a strong reference until the turn is done
    task.add_done_callback(_tasks.discard)

    async def stream():
        while True:
            ev = await queue.get()
            if ev is None:
                return
            yield f"event: {ev['type']}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/history")
async def history(user=Depends(current_user)):
    sess = await asyncio.to_thread(session_store.load, user.id)
    out = [{"role": m["role"], "content": m["content"]} for m in sess["messages"]
           if m["role"] in ("user", "assistant") and m.get("content")]
    return {"messages": out, "pending_confirmation": sess["pending_cid"]}


@router.delete("", status_code=204)
async def reset(user=Depends(current_user)):
    await asyncio.to_thread(session_store.reset, user.id)
