FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# model files come from the public Hugging Face repo, baked into the image at build time
ARG MODEL_REPO=KhanisonKNS/portfolio-intent-xlmr
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('${MODEL_REPO}', allow_patterns=['onnx/*'], local_dir='/app/hf')" && mv /app/hf/onnx /app/model && rm -rf /app/hf
COPY app.py .
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8080}"]
