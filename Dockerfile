FROM python:3.13-slim-bookworm

WORKDIR /app

# Make apt more resilient in CI and avoid stale indexes
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    apt-get update -o Acquire::Retries=5; \
    apt-get install -y --no-install-recommends \
        git git-lfs tini; \
    git lfs install --system; \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Split into its own layer: invalidated only when requirements.txt changes.
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Shown in the panel's rail; set by CI from the tag (or "edge" from main).
ARG VERSION=dev
ENV TEACADDY_VERSION=$VERSION

# Run as an unprivileged user. The folders it writes are created here so a fresh
# volume inherits the right owner; bind-mounted host folders must be writable by
# uid 1000 (see compose.yml).
RUN useradd --uid 1000 --create-home --shell /usr/sbin/nologin teacaddy \
 && mkdir -p /app/state /app/config /app/logs /backups/repositories \
 && chown -R teacaddy:teacaddy /app/state /app/config /app/logs /backups
USER teacaddy

EXPOSE 8080

# Healthy while the scheduler runs with the backup job registered (GET /healthz).
# Without UI_PASSWORD the panel, and so the endpoint, is off: then a live
# process is the only signal there is.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3   CMD ["python", "-c", "import os, sys, urllib.request as r; sys.exit(0) if not os.environ.get('UI_PASSWORD') else r.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('UI_PORT', '8080'), timeout=4)"]

# tini as PID 1 reaps orphaned git helpers (git-remote-https, git-lfs) that
# Python would otherwise leave behind as zombies.
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "main.py"]
