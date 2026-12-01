import json
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from . import admin, agent, auth, github, intent
from .config import settings
from .document_api import router as document_router
from .llm import Gemini
from .profile import load_profile, set_store
from .retrieval import Index
from .ratelimit import RateLimiter, client_ip

if settings.database_url:
    from .store import PgStore

    set_store(PgStore(settings.database_url))

app = FastAPI(title="Portfolio AI")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_methods=["GET", "POST"], allow_headers=["content-type"])
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(document_router)
limiter = RateLimiter(settings.rate_limit_per_hour, settings.daily_chat_limit)
_llm: Gemini | None = None
_index: Index | None = None

LIMIT_TEXT = {
    "ip": {"en": "You've asked a lot of questions. Please try again in a while.", "th": "คุณถามไปเยอะแล้ว ลองใหม่อีกสักพักนะครับ"},
    "global": {"en": "The AI reached its daily limit. Please reach out by email!", "th": "AI ถึงโควตาของวันนี้แล้ว ติดต่อทางอีเมลได้เลยครับ"},
}


def get_deps() -> tuple[Gemini, Index] | None:
    """Gemini client and profile index, created on first chat; None when no Gemini key is set."""
    global _llm, _index
    if not settings.gemini_api_keys:
        return None
    if _llm is None:
        _llm = Gemini(settings.gemini_api_keys, settings.gemini_models, settings.gemini_embed_model)
    doc = load_profile()
    if _index is None or _index.profile is not doc:  # the profile was edited: re-embed it
        _index = Index(_llm.embed, doc)
    return _llm, _index


USER_MAX_CHARS = 2000
ASSISTANT_MAX_CHARS = 16000  # earlier AI answers come back in the history and can be long
TOTAL_MAX_CHARS = 60000


class Msg(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=ASSISTANT_MAX_CHARS)

    @model_validator(mode="after")
    def user_length(self):
        if self.role == "user" and len(self.content) > USER_MAX_CHARS:
            raise ValueError(f"user messages are limited to {USER_MAX_CHARS} characters")
        return self


class ChatRequest(BaseModel):
    messages: list[Msg] = Field(min_length=1, max_length=20)
    lang: Literal["th", "en"] = "en"

    @model_validator(mode="after")
    def shape(self):
        if self.messages[0].role != "user" or self.messages[-1].role != "user":
            raise ValueError("first and last message must be from the user")
        if sum(len(m.content) for m in self.messages) > TOTAL_MAX_CHARS:
            raise ValueError("conversation too long")
        return self


@app.get("/api/profile")
def get_profile():
    return load_profile()


@app.get("/api/warm")
async def warm():
    """Called when the page opens: wakes the free-tier classifier before the first question."""
    label, _ = await intent.classify("hello")
    return {"classifier": label is not None}


@app.get("/api/repos")
async def get_repos():
    return await github.list_repos()


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@app.post("/api/chat")
async def chat(body: ChatRequest, request: Request):
    blocked = limiter.check(client_ip(request, settings.trust_proxy))
    msgs = [m.model_dump() for m in body.messages]

    async def stream():
        if blocked:
            yield _sse({"type": "error", "message": LIMIT_TEXT[blocked][body.lang]})
            yield _sse({"type": "done"})
            return
        deps = get_deps()
        if deps is None:
            yield _sse(agent._err("config", body.lang))
            yield _sse({"type": "done"})
            return
        async for event in agent.chat_events(msgs, body.lang, *deps, intent.classify):
            yield _sse(event)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# Production: serve the built React app from the same process (mounted last so /api wins).
if settings.frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="site")
