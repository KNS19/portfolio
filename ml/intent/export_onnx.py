"""Export the fine-tuned model to ONNX, quantize to int8, and check accuracy on the test set.

    python export_onnx.py   -> out/onnx/{model.onnx, tokenizer.json, labels.json}
"""
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from tokenizers import Tokenizer
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from check_data import LABELS, load

HERE = Path(__file__).parent
SRC, OUT = HERE / "out" / "model", HERE / "out" / "onnx"


def predict(session, tok, texts):
    enc = tok.encode_batch(texts)
    n = max(len(e.ids) for e in enc)
    ids = np.array([e.ids + [tok.token_to_id("<pad>")] * (n - len(e.ids)) for e in enc], dtype=np.int64)
    mask = np.array([[1] * len(e.ids) + [0] * (n - len(e.ids)) for e in enc], dtype=np.int64)
    return session.run(None, {"input_ids": ids, "attention_mask": mask})[0].argmax(-1)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    model = AutoModelForSequenceClassification.from_pretrained(SRC).eval()
    dummy = AutoTokenizer.from_pretrained(SRC)(["hello"], return_tensors="pt")
    fp32 = OUT / "model_fp32.onnx"
    torch.onnx.export(model, (dummy["input_ids"], dummy["attention_mask"]), fp32,
                      input_names=["input_ids", "attention_mask"], output_names=["logits"],
                      dynamic_axes={"input_ids": {0: "b", 1: "s"}, "attention_mask": {0: "b", 1: "s"}, "logits": {0: "b"}},
                      opset_version=17)
    quantize_dynamic(fp32, OUT / "model.onnx", weight_type=QuantType.QInt8)
    fp32.unlink()
    for f in ("tokenizer.json",):
        (OUT / f).write_bytes((SRC / f).read_bytes())
    (OUT / "labels.json").write_text(json.dumps(LABELS))

    tok = Tokenizer.from_file(str(OUT / "tokenizer.json"))
    tok.enable_truncation(64)
    sess = ort.InferenceSession(str(OUT / "model.onnx"), providers=["CPUExecutionProvider"])
    test = load("test")
    preds = predict(sess, tok, [r["text"] for r in test])
    acc = float(np.mean([LABELS[p] == r["label"] for p, r in zip(preds, test)]))
    size = (OUT / "model.onnx").stat().st_size / 1e6
    print(f"int8 onnx: {size:.0f} MB, test accuracy {acc:.4f}")
    assert acc >= 0.85, "quantized model lost too much accuracy"


if __name__ == "__main__":
    main()
