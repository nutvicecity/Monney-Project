FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# Mount a persistent volume at /data (Railway: add a Volume in the UI;
# Railway rejects the VOLUME instruction in Dockerfiles).
ENV DB_PATH=/data/bot.db
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
