# Stage 1: install dependencies in isolated prefix
FROM python:3.11-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 2: runtime
FROM python:3.11-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends util-linux \
    && rm -rf /var/lib/apt/lists/*
# Create non-root user (UID 1000)
RUN useradd -m -u 1000 scraper
# Copy installed packages from builder
COPY --from=builder /install /usr/local
WORKDIR /app
COPY --chown=scraper:scraper src/ ./src/
COPY docker-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
# Output volume for scraped data
VOLUME ["/app/output"]
# Entrypoint runs as root briefly to chown mounted output, then drops to scraper.
USER root
# Batch scraper does NOT listen on any port; EXPOSE intentionally omitted.
HEALTHCHECK NONE
ENTRYPOINT ["/entrypoint.sh"]
