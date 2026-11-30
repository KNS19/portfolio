"""Admin API: read and save the whole profile document."""
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import profile
from .auth import require_admin
from .store import VersionConflict

REQUIRED = ("name", "title", "about", "skills", "experience", "education", "projects", "contact")
LISTS = ("skills", "experience", "education", "projects")
MAX_STRING = 5000
MAX_DOC_BYTES = 200_000
router = APIRouter()


class SaveBody(BaseModel):
    doc: dict
    version: int


def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)


def validate(doc: dict) -> str | None:
    """The first problem with `doc`, or None when it is fine to save."""
    missing = [k for k in REQUIRED if k not in doc]
    if missing:
        return f"missing: {', '.join(missing)}"
    for k in LISTS:
        if not isinstance(doc[k], list) or not all(isinstance(x, dict) for x in doc[k]):
            return f"{k} must be a list of cards"
    if any(len(s) > MAX_STRING for s in _strings(doc)):
        return f"a text field is longer than {MAX_STRING} characters"
    if len(json.dumps(doc, ensure_ascii=False).encode()) > MAX_DOC_BYTES:
        return "profile is too large"
    return None


def _store():
    s = profile.get_store()
    if s is None:
        raise HTTPException(503, "no database configured")
    return s


@router.get("/api/admin/profile")
def read(_: str = Depends(require_admin)):
    row = _store().read()
    if row is None:
        profile.load_profile()  # seeds the row
        row = _store().read()
    return {"doc": row[0], "version": row[1]}


class ResetBody(BaseModel):
    version: int


@router.post("/api/admin/reset")
def reset(body: ResetBody, login: str = Depends(require_admin)):
    """Replace the saved profile with BackEnd/data/profile.json."""
    return save(SaveBody(doc=profile._json_profile(), version=body.version), login)


@router.put("/api/admin/profile")
def save(body: SaveBody, login: str = Depends(require_admin)):
    store = _store()
    problem = validate(body.doc)
    if problem:
        raise HTTPException(422, problem)
    try:
        version = store.write(body.doc, body.version, login)
    except VersionConflict:
        raise HTTPException(409, "the profile was changed elsewhere; reload and try again") from None
    profile.set_store(store)  # drop this instance's cache so the next read sees the save
    return {"version": version}
