# Docker and Container Configuration Guide

## Quick Start with Docker Desktop

### 1. Build the Docker Image

```bash
# From the llmwiki project directory
cd llmwiki

# Build the image
docker build -t llmwiki:latest .

# Or use docker compose (which builds automatically)
docker compose build
```

### 2. Run with Docker Desktop

#### Option A: Using Docker Compose (Recommended)

```bash
# Start services in background
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down

# Stop and delete all data
docker compose down -v
```

#### Option B: Using Docker CLI Directly

```bash
# Run the image
docker run -d \
  --name llmwiki \
  -p 127.0.0.1:8000:8000 \
  -v llmwiki_data:/home/llmwiki/data \
  llmwiki:latest

# View logs
docker logs -f llmwiki

# Stop container
docker stop llmwiki

# Remove container
docker rm llmwiki
```

### 3. Settings

No `.env` file is needed. Add your Gemini key in the app's Settings, and the server creates its own `SECRET_KEY`. Both are kept in the data volume.

To set them yourself, or to change the port, copy `.env.example` to `.env`:

```env
GEMINI_API_KEY=your-api-key-here
LLMWIKI_PORT=8001
```

Docker Compose reads this file automatically. A key in `.env` is used instead of one saved in the app.

### 4. Access the Application

Open your browser:
- **Frontend**: http://localhost:8000
- **API**: http://localhost:8000/api/
- **API Docs**: http://localhost:8000/docs (Swagger UI)

### 5. First-Time Setup

1. Register an account. The first one becomes the owner and controls the Gemini key
2. Create your first project
3. Configure Gemini API key in settings
4. Upload documents and start compiling your wiki!

## What the Compose File Does

- **Runs one service**, `llmwiki`, as an ordinary user rather than root
- **Keeps your data** in the `llmwiki_data` volume: the database and saved settings
- **Accepts connections from this computer only**. Remove `127.0.0.1:` from the port line to open it to your network
- **Checks health** every 30 seconds through `/api/health`
- **Restarts** the container if it stops, and limits its CPU, memory and logs

LLMwiki uses SQLite. PostgreSQL isn't supported yet: its driver isn't installed and it hasn't been tested.

## Useful Docker Commands

### Container Management
```bash
# List running containers
docker ps

# List all containers
docker ps -a

# View container logs
docker compose logs llmwiki
docker compose logs llmwiki -f  # Follow logs
docker compose logs llmwiki -n 50  # Last 50 lines

# Execute command in running container
docker compose exec llmwiki bash
docker compose exec llmwiki python -c "import sys; print(sys.version)"

# Inspect container details
docker compose ps llmwiki
```

### Image Management
```bash
# List images
docker images

# Remove image
docker rmi llmwiki:latest

# Tag image for registry
docker tag llmwiki:latest myregistry/llmwiki:v1.0

# Push to registry
docker push myregistry/llmwiki:v1.0
```

### Docker Compose Commands
```bash
# Start services
docker compose up
docker compose up -d  # Background mode

# Stop services
docker compose stop

# Start stopped services
docker compose start

# Restart services
docker compose restart

# Remove stopped services
docker compose rm

# View logs
docker compose logs
docker compose logs -f llmwiki

# Execute command in running service
docker compose exec llmwiki bash

```

## Troubleshooting

### Container won't start
```bash
# Check logs
docker compose logs llmwiki

# Common issues:
# 1. Port 8000 already in use
#    - Set LLMWIKI_PORT=8001 in .env
# 2. API key not set
#    - Add it in the app's Settings
# 3. Database permission issues
#    - Check volume permissions
```

### Database connection errors
```bash
# Verify database file exists
docker compose exec llmwiki ls -la /home/llmwiki/data
```

### Permission denied errors
```bash
docker compose exec -u root llmwiki chown -R llmwiki /home/llmwiki/data
docker compose restart
```

### Memory/CPU issues
Modify resource limits in `docker-compose.yml`:
```yaml
deploy:
  resources:
    limits:
      cpus: '4'
      memory: 4G
```

## Production Deployment

### 1. Set up a Reverse Proxy (nginx)
```nginx
upstream llmwiki {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name yourdomain.com;

    location / {
        proxy_pass http://llmwiki;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 2. Enable HTTPS with Let's Encrypt
```bash
# Using Certbot in Docker
docker run --rm -it \
  -v /etc/letsencrypt:/etc/letsencrypt \
  -v /var/www/certbot:/var/www/certbot \
  certbot/certbot certonly --webroot \
  -w /var/www/certbot \
  -d yourdomain.com
```

Run a single copy of the server. SQLite isn't meant to be shared between several.

## Development

Run the server and tests with Python instead; see the [README](README.md).

## Security Considerations

1. **Never commit secrets to version control**
   - Use `.env` file (add to `.gitignore`)
   - Use environment variables or secret management tools

2. **Use non-root user in container**
   - Dockerfile includes `useradd` for security

3. **Enable HTTPS in production**
   - Use reverse proxy with SSL termination
   - Let's Encrypt for free certificates

4. **Keep dependencies updated**
   ```bash
   pip install --upgrade pip
   pip-audit  # Check for vulnerabilities
   ```

5. **Scan images for vulnerabilities**
   ```bash
   trivy image llmwiki:latest
   ```

## Monitoring

### Docker Stats
```bash
# Monitor resource usage
docker compose stats llmwiki

# Monitor network
docker stats --no-stream
```

### Logging
```bash
# View all logs
docker compose logs

# Filter by service
docker compose logs llmwiki

# Last 100 lines
docker compose logs --tail=100

# Follow in real-time
docker compose logs -f

# Timestamp format
docker compose logs --timestamps
```

## Backup and Recovery

### Backup Database
```bash
# Docker: copies the database and saved settings to ./backup
docker compose cp llmwiki:/home/llmwiki/data ./backup
```

### Restore Database
```bash
# Docker
docker compose cp ./backup/llmwiki.db llmwiki:/home/llmwiki/data/llmwiki.db
docker compose exec -u root llmwiki chown -R llmwiki /home/llmwiki/data
docker compose restart
```

## Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [FastAPI Deployment Docs](https://fastapi.tiangolo.com/deployment/)
- [Docker Security Best Practices](https://docs.docker.com/engine/security/)
