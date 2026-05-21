#!/bin/sh
set -e
mkdir -p /app/output
chown -R scraper:scraper /app/output 2>/dev/null || true
exec runuser -u scraper -- python -m src "$@"
