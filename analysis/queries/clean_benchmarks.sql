-- Default dataset for analysis: every benchmark row except those that should
-- never appear in a result. Read-only; nothing is deleted from the database.
--
-- Excluded:
--   1. test_dune_dg_euler_sod: one row from a same-day reverted commit
--      (e471907, 11 Dec). Other benchmarks in that run are kept.
--   2. Apple CPUs: 7 runs from the dropped macOS DUNE leg (11-15 Dec). All
--      their benchmarks are excluded, not only the anchors.
--   3. Python other than 3.14.x: the 3.12 and 3.13 legs of the old GitHub
--      version matrix (12 Oct-13 Nov). Patch versions of 3.14 still vary.
--   4. Grid size n=601: the first test_process_data_extra_large runs
--      (26-27 Oct), before cb662d7 reduced that test to n=401.
--   5. Blacklisted CI job 45531054982-replica-2 (run_id 731, 25 Nov, EPYC
--      9V74): test_anchor_memcopy was 2.4x slower than normal in all rounds,
--      while the solver, matmul and the other memcopy anchors were normal.
--      Only blacklist runs with a documented measurement fault, never just
--      because a value is extreme.
--   6. Runs without both test_anchor_matmul and test_anchor_memcopy: 103 GitHub
--      runs from before the anchors were added (12 Oct-3 Nov). The n=301 solver
--      was about 12% faster up to 27 Oct, on all five CPU models with such runs,
--      for an unknown reason. Pooling them would inflate the variation. This way
--      the runtime and normalization tables also describe the same runs.
--
-- Kept, but be careful:
--   - test_anchor_matmul is multi-threaded for ALL dates, also after
--     test_anchor_matmul_1thread was added on 16 Dec. Tell them apart by name,
--     not date, and never pool the two.
--   - Local rows may have commit_sha = 'unknown'. If the analysis uses the
--     commit, use clean_benchmarks_with_commit.sql instead.
--   - Local and GitHub rows are both included; separate them on ci_provider.
--
-- Keep the exclusions in sync with the other .sql files in this directory.
SELECT
    r.id AS run_id,
    r.ingested_at,
    r.ci_provider,
    r.ci_workflow,
    r.ci_run_id,
    r.commit_sha,
    r.branch,
    r.python_version,
    r.cpu_brand,
    r.cpu_count,
    r.cpu_steal_pct,
    b.name,
    b.grid_n,
    b.disable_gc,
    b.rounds,
    b.iterations,
    b.mean_seconds,
    b.median_seconds,
    b.stddev_seconds,
    b.iqr_seconds,
    b.min_seconds,
    b.max_seconds,
    b.data_json  -- every timed round, in seconds
FROM benchmarks b
JOIN runs r ON r.id = b.run_id
WHERE b.name <> 'test_dune_dg_euler_sod'
  -- COALESCE: a bare NOT LIKE would also drop rows with a NULL cpu_brand
  AND COALESCE(r.cpu_brand, '') NOT LIKE 'Apple%'
  AND r.python_version LIKE '3.14.%'
  AND b.grid_n IS DISTINCT FROM 601  -- keeps NULL (anchors)
  AND r.ci_run_id IS DISTINCT FROM '45531054982-replica-2'  -- blacklisted
  AND r.id IN (  -- only runs with both anchors
      SELECT run_id FROM benchmarks
      WHERE name IN ('test_anchor_matmul', 'test_anchor_memcopy')
      GROUP BY run_id HAVING COUNT(DISTINCT name) = 2
  )
ORDER BY r.ingested_at, r.id, b.name;
