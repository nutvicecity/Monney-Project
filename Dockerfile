FROM python:3.13-slim
WORKDIR /app
# ffmpeg encodes marketing clips; Loma is a Thai font for clips and the rich menu image.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fonts-tlwg-loma-otf libcairo2 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# Mount a persistent volume at /data (Railway: add a Volume in the UI;
# Railway rejects the VOLUME instruction in Dockerfiles).
ENV DB_PATH=/data/bot.db
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
