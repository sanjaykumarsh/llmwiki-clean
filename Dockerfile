FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Run as an ordinary user. The data folder holds the database and saved settings.
RUN useradd -m -u 1000 llmwiki \
    && mkdir -p /home/llmwiki/data \
    && chown -R llmwiki:llmwiki /app /home/llmwiki

USER llmwiki

# Inside the container the server must listen on all addresses
ENV HOST=0.0.0.0 \
    PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////home/llmwiki/data/llmwiki.db \
    LLMWIKI_ENV_FILE=/home/llmwiki/data/.env

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"]

CMD ["python", "server.py"]
