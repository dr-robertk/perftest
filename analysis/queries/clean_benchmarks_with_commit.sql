-- clean_benchmarks.sql, further restricted to rows with a known commit.
-- Use this when comparing or grouping by code version. Read-only.
--
-- Local runs up to 11 Dec recorded commit_sha = 'unknown' (git refused to read
-- the bind-mounted repo). Their timings are valid, so only commit-based
-- analysis needs to drop them. Filtering on the value rather than a cutoff
-- date keeps the good local runs from 11-13 Dec.
--
-- See clean_benchmarks.sql for the other exclusions and caveats.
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
  AND r.commit_sha <> 'unknown'  -- also drops NULL
ORDER BY r.ingested_at, r.id, b.name;
