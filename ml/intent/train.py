"""Fine-tune xlm-roberta-base to classify portfolio chat questions into 8 intents.

    python train.py            # trains, evaluates on data/test.jsonl, saves out/model + out/report.json
"""
import json
import os
import random
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from check_data import LABELS, load

BASE = os.getenv("BASE_MODEL", "intfloat/multilingual-e5-small")
OUT = Path(__file__).parent / os.getenv("OUT_DIR", "out")
SEED, EPOCHS, LR, BATCH, MAX_LEN = 42, int(os.getenv("EPOCHS", 30)), float(os.getenv("LR", 1e-4)), 16, 64


def batches(tok, rows, shuffle):
    def collate(b):
        enc = tok([r["text"] for r in b], padding=True, truncation=True, max_length=MAX_LEN, return_tensors="pt")
        enc["labels"] = torch.tensor([LABELS.index(r["label"]) for r in b])
        return enc
    return DataLoader(rows, batch_size=BATCH, shuffle=shuffle, collate_fn=collate)


@torch.no_grad()
def predict(model, loader, device):
    model.eval()
    preds, gold = [], []
    for b in loader:
        b = {k: v.to(device) for k, v in b.items()}
        preds += model(**{k: v for k, v in b.items() if k != "labels"}).logits.argmax(-1).tolist()
        gold += b["labels"].tolist()
    return gold, preds


def main():
    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)), label2id={l: i for i, l in enumerate(LABELS)}
    ).to(device)
    train_dl, test_dl = batches(tok, load("train"), True), batches(tok, load("test"), False)
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    steps = EPOCHS * len(train_dl)
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    for epoch in range(EPOCHS):
        model.train()
        total = 0.0
        for b in train_dl:
            b = {k: v.to(device) for k, v in b.items()}
            with torch.autocast(device, enabled=device == "cuda"):
                loss = model(**b).loss
            opt.zero_grad()
            scaler.scale(loss).backward()
            scaler.step(opt); scaler.update(); sched.step()
            total += loss.item()
        gold, preds = predict(model, test_dl, device)
        print(f"epoch {epoch + 1}: loss {total / len(train_dl):.3f}  test acc {accuracy_score(gold, preds):.3f}")

    gold, preds = predict(model, test_dl, device)
    report = {
        "base_model": BASE, "labels": LABELS, "train_size": len(train_dl.dataset), "test_size": len(test_dl.dataset),
        "epochs": EPOCHS, "lr": LR, "batch": BATCH,
        "test_accuracy": round(accuracy_score(gold, preds), 4),
        "test_macro_f1": round(f1_score(gold, preds, average="macro"), 4),
        "confusion_matrix": confusion_matrix(gold, preds, labels=list(range(len(LABELS)))).tolist(),
        "errors": [{"text": r["text"], "gold": r["label"], "pred": LABELS[p]} for r, g, p in zip(test_dl.dataset, gold, preds) if g != p],
    }
    OUT.mkdir(exist_ok=True)
    model.save_pretrained(OUT / "model"); tok.save_pretrained(OUT / "model")
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("test_accuracy", "test_macro_f1")}), "errors:", len(report["errors"]))


if __name__ == "__main__":
    main()
