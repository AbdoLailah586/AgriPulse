FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8000
ENV PYTHONPATH=/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-cloud.txt .
RUN pip install --no-cache-dir -r requirements-cloud.txt

# Pre-warm ChromaDB lightweight ONNX embedding model (~79 MB) at image build time
RUN python -c "import chromadb.utils.embedding_functions as ef; ef.DefaultEmbeddingFunction()(['agripulse warmup'])"

COPY backend/ ./backend/
COPY ml/models/strict/ ./ml/models/strict/
COPY ml/src/ ./ml/src/
COPY rag/rag_engine.py ./rag/rag_engine.py
COPY rag/chroma_db/ ./rag/chroma_db/
COPY rag/kb/ ./rag/kb/
COPY cv/inference.py ./cv/inference.py
COPY cv/correlator.py ./cv/correlator.py
COPY cv/models/ ./cv/models/
COPY docs/tsnem/ ./docs/tsnem/
COPY docs/SYSTEM_AUDIT_AND_RECONCILIATION.md ./docs/SYSTEM_AUDIT_AND_RECONCILIATION.md

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
