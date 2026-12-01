import logging
from typing import Literal

import httpx
from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from . import document_match
from .config import settings
from .profile import load_profile
from .ratelimit import client_ip

router = APIRouter()
log = logging.getLogger(__name__)
LIMIT = 4_000_000
TYPES = {"application/pdf": b"%PDF-", "image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}


@router.post("/api/chat/document")
async def compare(request: Request, lang: Literal["th", "en"] = "en"):
    from .main import LIMIT_TEXT, get_deps, limiter

    def error(code, en, th):
        return JSONResponse({"message": th if lang == "th" else en}, status_code=code)

    kind = request.headers.get("content-type", "").split(";")[0]
    if kind not in TYPES:
        return error(415, "Choose a PDF, JPG, or PNG file.", "เลือกไฟล์ PDF, JPG หรือ PNG ครับ")
    data = bytearray()
    async for part in request.stream():
        if len(data) + len(part) > LIMIT:
            return error(413, "Use a file up to 4 MB.", "ขอไฟล์ไม่เกิน 4 MB ครับ")
        data.extend(part)
    if not data.startswith(TYPES[kind]):
        return error(415, "This file does not look like the selected format.", "รูปแบบไฟล์ไม่ตรงกับชนิดที่เลือกครับ")
    if not settings.document_uploads_enabled or not settings.ocr_url or not settings.ocr_token:
        return error(503, "Document reading is unavailable.", "ระบบอ่านเอกสารยังไม่พร้อมครับ")
    blocked = limiter.check(client_ip(request, settings.trust_proxy))
    if blocked:
        return JSONResponse({"message": LIMIT_TEXT[blocked][lang]}, status_code=429)
    try:
        deps = await run_in_threadpool(get_deps)
        if deps is None:
            return error(503, "The assistant is unavailable.", "ผู้ช่วยยังไม่พร้อมครับ")
        async with httpx.AsyncClient(timeout=18) as client:
            response = await client.post(settings.ocr_url, content=bytes(data), headers={
                "Content-Type": kind, "Authorization": f"Bearer {settings.ocr_token}",
            })
        if response.status_code == 422:
            return error(422, "Please send a short, readable job document with up to 3 pages.",
                         "ขอเอกสารเกณฑ์งานฉบับสั้นที่อ่านชัดและมีไม่เกิน 3 หน้าครับ")
        response.raise_for_status()
        text = response.json()["text"].strip()
        if not text:
            return error(422, "I couldn’t read the text. Try a clearer image or PDF.", "อ่านข้อความไม่ได้ครับ ลองส่งภาพที่ชัดขึ้นหรือ PDF")
        reply = await run_in_threadpool(document_match.answer, deps[0], load_profile(), text[:12000], lang)
        return {"text": reply}
    except Exception as exc:
        log.warning("Document comparison unavailable (%s)", type(exc).__name__)
        return error(503, "I couldn’t compare this document right now. Please try again.", "ตอนนี้ยังเทียบเอกสารไม่ได้ครับ ลองใหม่อีกครั้ง")
