# perftest

Experimental infrastructure for a master's thesis on reliable performance
regression detection in heterogeneous CI/CD environments (Lund University;
supervisor Robert Klöfkorn, examiner Tony Stillfjord). Contributors: Patrik
Liedbeck and Lukas Elmlund. The thesis goal document lives in a separate,
SSH-only repo (`plankan39/thesis-perftest`) — clone it over SSH, not HTTPS.

## Commit/PR convention — read this first

**Do not add `Co-Authored-By: Claude` or "Generated with Claude Code" lines
to commits or PRs in this repo.** This overrides Claude Code's default
attribution behavior. (History note: three early commits had this trailer
stripped via `git filter-branch` + force-push at explicit request before
this rule existed — don't reintroduce it.)

## What's actually in this repo

Two independent tracks, on two separate CI workflows, feeding two separate
places:

**1. The Python solver + anchor pipeline** (`.github/workflows/testall.yml`)
— the main thesis vehicle. Everything below is about this track.

**2. A DUNE-based compute-heavy test suite** (`.github/workflows/dunetests.yml`,
`testing/`, `clone-modules`, `package`, `ossetup`) — added later, runs its
own CI (manual `workflow_dispatch` only, ubuntu + macOS). After building
DUNE it runs `testing/test_dune_dg.py` (pytest-benchmark around the
dune-fem-dg Euler/Sod solve, same setup as `testdg.py`) **together with
`test_anchors.py`** in the same job, and ingests the JSON into the same
Supabase tables (`ci_workflow='testing dune '`, `ci_run_id` suffixed
`dune-<OS>-<idx>`). `test_dune_dg.py` skips itself wherever `dune.femdg`
isn't importable, so the root `pytest` run in `testall.yml` is unaffected.
The local-baseline image *does* build DUNE (baked into `/opt/dune-env`,
same branch/modules as CI), so the laptop runs the DUNE test every cycle.
Changing the DUNE branch means `docker compose build` — unlike repo edits,
DUNE is not picked up through the bind mount.

## Track 1: benchmark design

- `solveDirichletNeumann` (`singleThread.py`, `config.py`, `room.py`) — a
  3-room Dirichlet-Neumann domain-decomposition heat-equation solve,
  parameterized by grid size `n`. Three sizes in `test_perf_time.py`:
  `test_process_data` (n=101), `test_process_data_large` (n=301, the main
  one studied), `test_process_data_extra_large` (n=401). Plus
  `test_process_data_large_gc_disabled` — identical to the n=301 test but
  with `disable_gc=True`, testing whether Python's GC is a noise source.
- **Anchors** (`anchor_matmul.py`, `anchor_memcopy.py`,
  `anchor_memcopy_optimized.py`) — fixed calibration benchmarks run
  alongside the solver, used to normalize out hardware/contention noise:
  `target_time / anchor_time`. `matmul` is compute/FLOP-bound; `memcopy` is
  memory-bandwidth-bound (STREAM-triad style). They track *different*
  things well: memcopy explains most of the between-CPU-model spread,
  matmul tracks within-model (run-to-run, same hardware) noise better. The
  geometric mean of both ratios balances the two, with caveats — see the
  Findings artifact linked below before leaning on this.
  - `anchor_memcopy_optimized.py` is a deliberately allocation-free twin of
    `anchor_memcopy.py` (pre-allocated buffers, no per-call regeneration).
    Keep both — don't delete the original, they're being actively compared.
    `test_anchors.py` has `iterations=10/30/100` variants of the optimized
    one (same anchor, different batch size per timed sample) testing where
    noise stops dropping as batch size grows; still accumulating data.

## Data pipeline

- **Supabase (Postgres)**, not SQLite/Firebase — chosen for SQL
  joins/aggregation and concurrent writers across the CI matrix.
- `ingest_benchmarks.py` parses pytest-benchmark JSON into `runs` (one row
  per CI job) and `benchmarks` (one row per test). Idempotent via dedup on
  `(commit_sha, python_version, ci_run_id, ci_job)`.
- `analyze_benchmarks.py` — local analysis CLI (`--full` for detail).
- Both scripts load `SUPABASE_DB_URL` from a local, **gitignored** `.env`.
  Each contributor needs their own `.env` with the connection string — ask
  Patrik for it, it isn't and shouldn't be committed.
- CI (`testall.yml`) triggers on push/PR to main and hourly via cron; matrix
  is `replica: [1,2,3]` all on Python 3.14 (Python version was shown not to
  matter, so the matrix now just gets more same-condition samples instead).
  `CI_MATRIX_LABEL` env var disambiguates the 3 replicas in `ci_run_id`
  since `GITHUB_RUN_ID`/`GITHUB_JOB` are identical across matrix legs.
- A Dockerized **local baseline** (`Dockerfile`, `docker-compose.yml`,
  `run_local_baseline.sh`) runs the same suite hourly on a dedicated,
  single-tenant laptop (Intel i5-7300HQ) as a zero-contention reference —
  tagged `ci_provider='local'`. The repo is bind-mounted into the
  container, not baked in, specifically so script/test edits take effect
  without a rebuild — **but this only just got fixed** (2026-12-01): the
  entrypoint script had been accidentally `COPY`'d into the image at build
  time, so it had been silently running a stale version since the
  container's first build. If local data still looks off, check whether
  the laptop's image has actually been rebuilt since.

## Known gotchas

- Postgres's `IS` only accepts `NULL`/`TRUE`/`FALSE` (unlike SQLite) — use
  `IS NOT DISTINCT FROM` for null-safe equality on nullable columns.
- Supabase's **direct** connection is IPv6-only; GitHub Actions lacks
  outbound IPv6. Use the **pooler** connection string, not `db.<ref>.supabase.co`.
- `pytest-benchmark` 5.3.0 breaks on `pytest>=9.2.0` (relies on a removed
  private attribute) — pinned `pytest<9.2.0` in `pyproject.toml`, CI, and
  the Dockerfile. Don't unpin without checking that upstream fixed it.
- A root-owned container touching a host-owned bind mount makes git refuse
  to read repo info ("detected dubious ownership"), which pytest-benchmark
  silently reports as the literal string `"unknown"` instead of erroring.
  Fixed via `git config --global --add safe.directory /app` in the
  Dockerfile — needed again if the mount path or container user changes.
- `CREATE TABLE IF NOT EXISTS` is a no-op on an existing table — schema
  changes need an explicit `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`
  migration, not just an edit to the `CREATE TABLE` statement.
- Whenever a new test variant or measurement methodology is added, check
  whether the database can actually tell it apart from the old one (new
  column, or at minimum a distinct test name) — this has bitten us twice
  already (`iterations`, `disable_gc` were invisible for a while).

## Where the actual findings live

Full results, methodology discussion, and an activity log are kept as
Claude artifacts (not in this repo, since they update frequently):
**Perftest Findings**, **Perftest Weekly Log**, **Perftest Status Report**,
**Perftest Data Dictionary** — ask Patrik for the links if you don't have
them.
