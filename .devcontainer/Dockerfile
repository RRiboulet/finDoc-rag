FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    wget \
    git \
    gnupg \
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
    && rm -rf /var/lib/apt/lists/*

# Install Docker CLI only (daemon comes from host socket mount)
RUN curl -fsSL https://download.docker.com/linux/debian/gpg | gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg && \
    echo "deb [arch=arm64 signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/debian bookworm stable" > /etc/apt/sources.list.d/docker.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends docker-ce-cli docker-compose-plugin && \
    rm -rf /var/lib/apt/lists/*

RUN groupadd -g 1001 ubuntu && useradd -u 1001 -g ubuntu -m -s /bin/bash ubuntu

USER ubuntu
WORKDIR /home/ubuntu

# Install Vibe CLI and core Python packages
RUN pip install --user --break-system-packages \
    mistral-vibe \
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
    langfuse

RUN mkdir -p /home/ubuntu/.vibe/skills

ENV PATH="/home/ubuntu/.local/bin:$PATH"
ENV PYTHONUNBUFFERED=1

WORKDIR /workspaces/finDoc-rag
