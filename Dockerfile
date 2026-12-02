FROM python:3.11-slim-bookworm

WORKDIR /app

# Make apt more resilient in CI and avoid stale indexes
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    apt-get update -o Acquire::Retries=5; \
    apt-get install -y --no-install-recommends \
        git git-lfs tini; \
    git lfs install; \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Split into its own layer: invalidated only when requirements.txt changes.
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-create the runtime state directory used by shared/last_run.py so the first
# job-run write doesn't race with mkdir under concurrent jobs.
RUN mkdir -p /app/state

# Config volume for the UI-owned .env (see README: compose prerequisites).
RUN mkdir -p /app/config

EXPOSE 8080

# tini as PID 1 reaps orphaned git helpers (git-remote-https, git-lfs) that
# Python would otherwise leave behind as zombies.
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "main.py"]
