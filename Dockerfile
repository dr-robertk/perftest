FROM python:3.12-slim

# git is required by pytest-benchmark to read commit_info (commit sha, branch, etc.)
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# The bind-mounted repo at /app is owned by the host user, not the
# container's (root), which makes git refuse to operate on it ("detected
# dubious ownership") - pytest-benchmark swallows that failure and reports
# commit_info.id as the literal string "unknown" instead of raising, which
# is why every local run so far has commit_sha='unknown' in the database.
RUN git config --global --add safe.directory /app

# Pin pytest <9.2.0: pytest-benchmark 5.3.0 breaks on it (relies on a private
# pytest attribute removed in 9.2.0) - same pin used in pyproject.toml and CI.
RUN pip install --no-cache-dir \
    numpy scipy psycopg2-binary \
    "pytest>=9.1.1,<9.2.0" "pytest-benchmark>=5.3.0"

# The actual repo (including run_local_baseline.sh itself) is bind-mounted
# to /app at runtime (see docker-compose.yml) rather than baked in, so
# `git pull` on the host takes effect on the next container restart without
# rebuilding the image, and pytest-benchmark can read the real .git history
# for commit_info. Run the entrypoint via `sh` from that live path rather
# than COPYing a frozen snapshot into the image - a COPY'd copy would have
# silently stopped tracking edits to the script (steal-time capture,
# platform diagnostics, etc. were all added after this container's first
# build and never took effect locally because of exactly that).
WORKDIR /app

ENTRYPOINT ["sh", "/app/run_local_baseline.sh"]
