# Stage 1: install dependencies in isolated prefix
FROM python:3.11-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 2: runtime
FROM python:3.11-slim
# Create non-root user (UID 1000)
RUN useradd -m -u 1000 scraper
# Copy installed packages from builder
COPY --from=builder /install /usr/local
WORKDIR /app
COPY --chown=scraper:scraper src/ ./src/
# Output volume for scraped data
VOLUME ["/app/output"]
USER scraper
# Batch scraper does NOT listen on any port; EXPOSE intentionally omitted.
HEALTHCHECK NONE
ENTRYPOINT ["python", "-m", "src"]
