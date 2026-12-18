FROM python:3.11-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    wget \
    git \
    build-essential \
    libpq-dev \
    poppler-utils \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    nodejs \
    npm \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -g 1001 ubuntu && useradd -u 1001 -g ubuntu -m -s /bin/bash ubuntu

RUN curl -fsSL https://get.docker.com -o get-docker.sh && \
    sh get-docker.sh && \
    rm get-docker.sh

RUN npm install -g @devcontainers/cli

USER ubuntu
WORKDIR /home/ubuntu

RUN curl -fsSL https://vibe.mistral.ai/install.sh | bash || echo "Vibe install skipped"

RUN mkdir -p /home/ubuntu/.vibe/skills

RUN pip install --user --break-system-packages \
    llama-index \
    llama-index-llm-mistralai \
    llama-index-embeddings-mistralai \
    llama-index-vector-stores-qdrant \
    qdrant-client \
    fastapi \
    "uvicorn[standard]" \
    streamlit \
    python-multipart \
    pypdf \
    python-dotenv \
    pytest \
    pytest-asyncio \
    pytest-cov \
    ruff \
    black \
    mypy \
    ragas \
    langfuse \
    sentence-transformers \
    torch --index-url https://download.pytorch.org/whl/cpu

ENV PATH="/home/ubuntu/.local/bin:$PATH"
ENV PYTHONUNBUFFERED=1

WORKDIR /workspaces/finDoc-rag
