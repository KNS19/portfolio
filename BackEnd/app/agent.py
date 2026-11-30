"""Chat pipeline: intent classifier -> retrieval within that section -> one Gemini call."""
import asyncio
import logging
from typing import AsyncIterator

from .llm import QuotaExhausted
from .profile import SECTIONS, load_profile, pick
from .prompts import build_prompt, build_system

log = logging.getLogger(__name__)
CONFIDENT = 0.6

ERRORS = {
    "config": {"en": "AI is not configured yet.", "th": "ยังไม่ได้ตั้งค่า AI"},
    "busy": {"en": "AI is busy right now, please try again shortly.", "th": "ตอนนี้ AI ยุ่งอยู่ ลองใหม่อีกสักครู่นะครับ"},
    "down": {"en": "AI is temporarily unavailable, please try again.", "th": "AI ใช้งานไม่ได้ชั่วคราว ลองใหม่อีกครั้งนะครับ"},
}


def _err(key: str, lang: str) -> dict:
    return {"type": "error", "message": ERRORS[key][lang]}


def _greeting(lang: str) -> str:
    name = pick(load_profile().get("name"), lang).split()[0]
    return {"en": f"Hi! Ask me anything about {name}'s projects, skills, experience or how to get in touch.",
            "th": f"สวัสดีครับ ถามเรื่องผลงาน ทักษะ ประสบการณ์ หรือช่องทางติดต่อของ{name}ได้เลยครับ"}[lang]


async def chat_events(messages: list[dict], lang: str, llm, index, classify) -> AsyncIterator[dict]:
    question = messages[-1]["content"]
    label, score = await classify(question)
    sure = label is not None and score >= CONFIDENT
    yield {"type": "tool_start", "name": "classify", "input": {"section": label if sure else ""}}
    yield {"type": "tool_end", "name": "classify"}
    # only greetings get a canned reply: off_topic misfires on real questions ("elevator pitch"), so Gemini decides
    if sure and label == "greeting" and len(question) <= 40:  # "hi, what projects do you have?" still needs an answer
        yield {"type": "text", "text": _greeting(lang)}
        yield {"type": "done"}
        return

    section = label if sure and label in SECTIONS else None
    # include the previous visitor turn so follow-ups ("the second one") still retrieve the right chunks
    prev = [m["content"] for m in messages[:-1] if m["role"] == "user"][-1:]
    query = " ".join(prev + [question])
    yield {"type": "tool_start", "name": "search", "input": {"section": section or "all"}}
    try:
        # a known section is small (<=6 chunks): send all of it so "list your projects" sees every project
        hits = await asyncio.to_thread(index.search, query, section, lang, 6 if section else 4)
        yield {"type": "tool_end", "name": "search"}
        answer = await asyncio.to_thread(llm.generate, build_system(load_profile()),
                                         build_prompt(messages[:-1], hits, question, lang))
    except QuotaExhausted:
        answer, err = "", "busy"
    except Exception:
        log.exception("chat failed")
        answer, err = "", "down"
    else:
        err = "down"
    yield {"type": "text", "text": answer} if answer else _err(err, lang)
    yield {"type": "done"}
