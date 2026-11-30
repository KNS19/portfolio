"""Sanity check for the intent dataset: python check_data.py -> ok"""
import json
import re
from collections import Counter
from pathlib import Path

LABELS = ["about", "skills", "experience", "education", "projects", "contact", "greeting", "off_topic"]
DATA = Path(__file__).parent / "data"


def load(name):
    return [json.loads(l) for l in (DATA / f"{name}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s):
    return re.sub(r"[\s\W_]+", "", s.lower())


def main():
    train, test = load("train"), load("test")
    for rows, minimum, name in ((train, 30, "train"), (test, 8, "test")):
        c = Counter(r["label"] for r in rows)
        assert set(c) == set(LABELS), f"{name}: labels {sorted(c)}"
        low = {k: v for k, v in c.items() if v < minimum}
        assert not low, f"{name}: too few examples {low}"
    overlap = {norm(r["text"]) for r in train} & {norm(r["text"]) for r in test}
    assert not overlap, f"train/test overlap: {overlap}"
    print("ok", len(train), "train", len(test), "test")


if __name__ == "__main__":
    main()
