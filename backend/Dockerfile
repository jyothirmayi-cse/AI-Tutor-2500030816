# Python backend image
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install OS packages required by Python dependencies and scanned-PDF OCR.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libgomp1 tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching.
COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && pip install -r requirements.txt

# Copy backend application source.
COPY . .

# Default API port. Override APP_PORT at runtime if needed.
EXPOSE 2027

# Bind to all interfaces inside the container.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${APP_PORT:-2027}"]
