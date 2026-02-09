FROM python:3.11-slim

WORKDIR /app

# Dependency'leri önce kopyala (cache katmanı)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Uygulama kodunu kopyala
COPY . .

# Cloud Run PORT env variable kullanır
ENV PORT=8080

EXPOSE 8080

# Cloud Run'da $PORT kullanılır
CMD ["sh", "-c", "uvicorn src.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
