import os
import secrets
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore

from PIL import Image
from images import read_image

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
LIMIT = 4_000_000
MAX_PAGES = 3
SIGNATURES = {"application/pdf": b"%PDF-", "image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}
slot = BoundedSemaphore(1)


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, timeout=10).stdout.decode("utf-8", errors="replace")


def extract(path, kind):
    if kind != "application/pdf":
        return read_image(path, command)
    info = command("pdfinfo", str(path))
    pages = next((int(line.split(":")[1]) for line in info.splitlines() if line.startswith("Pages:")), 0)
    if not 1 <= pages <= MAX_PAGES:
        raise ValueError("page limit")
    output = []
    for page in range(1, pages + 1):
        page_num = str(page)
        text = command("pdftotext", "-f", page_num, "-l", page_num, "-layout", str(path), "-")
        if sum(ch.isalnum() for ch in text) < 20:
            image = path.parent / "page"
            command("pdftoppm", "-f", page_num, "-l", page_num, "-scale-to", "1800",
                    "-singlefile", "-png", str(path), str(image))
            text = read_image(image.with_suffix(".png"), command)
        output.append(text.strip())
    return "\n\n".join(output)


def read_upload(data, kind):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "upload"
        path.write_bytes(data)
        text = extract(path, kind)
        if len(text) > 12000:
            raise ValueError('text limit')
        return text


@app.post("/extract")
async def read_document(request: Request):
    token = os.getenv("OCR_TOKEN", "")
    supplied = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not token or not secrets.compare_digest(supplied.encode(), token.encode()):
        raise HTTPException(401)
    kind = request.headers.get("content-type", "")
    if kind not in SIGNATURES:
        raise HTTPException(415)
    if not slot.acquire(blocking=False):
        raise HTTPException(503)
    try:
        data = bytearray()
        async for part in request.stream():
            if len(data) + len(part) > LIMIT:
                raise HTTPException(413)
            data.extend(part)
        if not data.startswith(SIGNATURES[kind]):
            raise HTTPException(415)
        try:
            text = await run_in_threadpool(read_upload, data, kind)
            return {"text": text}
        except (ValueError, OSError, Image.DecompressionBombError, subprocess.SubprocessError):
            raise HTTPException(422, "Unreadable document or page limit exceeded")
    finally:
        slot.release()
