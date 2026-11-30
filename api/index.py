"""Vercel entry point: the FastAPI app from BackEnd/ serves /api/*."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "BackEnd"))

from app.main import app  # noqa: E402,F401
