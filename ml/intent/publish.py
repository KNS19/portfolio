"""Upload the trained model (fp16) and its int8 ONNX export to Hugging Face.

Run `huggingface-cli login` once first (write token). Then:  python publish.py
"""
import shutil
from pathlib import Path

import torch
from huggingface_hub import HfApi, whoami
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).parent
MODEL_REPO = "portfolio-intent-xlmr"


def main():
    user = whoami()["name"]
    api = HfApi()
    stage = HERE / "out" / "upload"
    shutil.rmtree(stage, ignore_errors=True)
    model = AutoModelForSequenceClassification.from_pretrained(HERE / "out" / "model", torch_dtype=torch.float16)
    model.save_pretrained(stage)  # fp16 halves the download for the Space
    AutoTokenizer.from_pretrained(HERE / "out" / "model").save_pretrained(stage)
    shutil.copy(HERE / "MODEL_CARD.md", stage / "README.md")
    shutil.copy(HERE / "out" / "report.json", stage / "report.json")
    api.create_repo(f"{user}/{MODEL_REPO}", exist_ok=True)
    api.upload_folder(repo_id=f"{user}/{MODEL_REPO}", folder_path=stage, commit_message="Upload intent classifier")
    api.upload_folder(repo_id=f"{user}/{MODEL_REPO}", folder_path=HERE / "out" / "onnx", path_in_repo="onnx",
                      commit_message="Add int8 ONNX export")  # used by serve/Dockerfile
    print(f"model: https://huggingface.co/{user}/{MODEL_REPO}")


if __name__ == "__main__":
    main()
