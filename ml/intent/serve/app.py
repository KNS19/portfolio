"""Intent classifier API for the portfolio chat: int8 ONNX (fine-tuned multilingual-e5-small), no torch, ~240 MB RAM."""
import json
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI
from pydantic import BaseModel, Field
from tokenizers import Tokenizer

MODEL_DIR = Path(os.getenv("MODEL_DIR", Path(__file__).parent / "model"))
LABELS = json.loads((MODEL_DIR / "labels.json").read_text())
tok = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
tok.enable_truncation(64)
opts = ort.SessionOptions()
opts.intra_op_num_threads = 1
opts.enable_cpu_mem_arena = False  # ~85 MB less RAM; Render free has 512 MB
opts.enable_mem_pattern = False
session = ort.InferenceSession(str(MODEL_DIR / "model.onnx"), opts, providers=["CPUExecutionProvider"])
app = FastAPI(title="Portfolio intent classifier")


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@app.get("/")
def health():
    return {"ok": True, "labels": LABELS}


@app.post("/classify")
def classify(q: Query):
    ids = tok.encode(q.text[:300]).ids
    logits = session.run(None, {"input_ids": np.array([ids], dtype=np.int64),
                                "attention_mask": np.ones((1, len(ids)), dtype=np.int64)})[0][0]
    probs = np.exp(logits - logits.max())
    probs /= probs.sum()
    i = int(probs.argmax())
    return {"label": LABELS[i], "score": round(float(probs[i]), 4)}
