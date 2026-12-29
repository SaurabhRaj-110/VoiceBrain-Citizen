FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-hin && rm -rf /var/lib/apt/lists/*
ENV OCR_LANGUAGES=eng+hin
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m citizen && mkdir -p var data/approved_pack && chown citizen var
COPY backend backend
COPY data/test_fixtures data/test_fixtures
COPY data/prayagraj data/prayagraj
COPY --from=ui /ui/dist frontend/dist
USER citizen
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--ws-max-size", "131072"]
