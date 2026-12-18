FROM python:3.14.10-slim

# git is required by pytest-benchmark to read commit_info (commit sha, branch, etc.)
# The rest is the toolchain for building DUNE (testing/testdg.py).
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
        build-essential cmake pkg-config libopenmpi-dev openmpi-bin \
        libsuitesparse-dev libsuperlu-dev zlib1g-dev \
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
    numpy scipy psycopg2-binary threadpoolctl \
    "pytest>=9.1.1,<9.2.0" "pytest-benchmark>=5.3.0"

# DUNE for the DG test, built like testing/completeSourceInEnv.sh in
# dunetests.yml: same modules/branch, built with a venv active so the python
# bindings install into it. Baked into the image (not the bind mount), so
# changing DUNE_BRANCH needs `docker compose build`.
ARG DUNE_DOWNLOAD=https://gitlab.maths.lu.se/dune
ARG DUNE_BRANCH=s2026.11
RUN python -m venv /opt/dune-env \
    && /opt/dune-env/bin/pip install --no-cache-dir matplotlib mpi4py scipy numpy \
       "pytest>=9.1.1,<9.2.0" pytest-benchmark psycopg2-binary threadpoolctl \
    && mkdir /opt/repos && cd /opt/repos \
    && for m in dune-common dune-geometry dune-grid dune-istl dune-localfunctions \
                dune-fem dune-fem-dg dune-alugrid dune-spgrid; do \
         git clone --depth 1 --branch "$DUNE_BRANCH" "$DUNE_DOWNLOAD/$m.git" "$m" || exit 1; \
       done \
    && . /opt/dune-env/bin/activate \
    && dune-common/bin/dunecontrol --module=dune.fem.dg all

# DUNE initializes MPI on import, and Open MPI refuses to run as root without these
ENV OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1 DUNEPY_DISABLE_PLOTTING=1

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
