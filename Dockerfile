FROM python:3.13-slim

WORKDIR /app

# System libraries required for OpenCV headless & ReportLab
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p backend/uploads/vision downloads logs

EXPOSE 8000

CMD ["sh", "-c", "python -m backend.database && uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
