-- Number of datapoints per test in the clean dataset. Read-only.
-- One datapoint = one benchmark row = one test in one run (its rounds are
-- already summarized in that row).
--
-- Uses the same exclusions as clean_benchmarks.sql; keep them in sync.
SELECT
    b.name,
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE r.ci_provider = 'github') AS github,
    COUNT(*) FILTER (WHERE r.ci_provider = 'local') AS local_baseline,
    COUNT(DISTINCT r.cpu_brand) FILTER (WHERE r.ci_provider = 'github') AS github_cpu_models,
    MIN(r.ingested_at)::date AS first_seen,
    MAX(r.ingested_at)::date AS last_seen
FROM benchmarks b
JOIN runs r ON r.id = b.run_id
WHERE b.name <> 'test_dune_dg_euler_sod'
  AND COALESCE(r.cpu_brand, '') NOT LIKE 'Apple%'
  AND r.python_version LIKE '3.14.%'
  AND b.grid_n IS DISTINCT FROM 601  -- keeps NULL (anchors)
  AND r.ci_run_id IS DISTINCT FROM '45531054982-replica-2'  -- blacklisted
  AND r.id IN (  -- only runs with both anchors
      SELECT run_id FROM benchmarks
      WHERE name IN ('test_anchor_matmul', 'test_anchor_memcopy')
      GROUP BY run_id HAVING COUNT(DISTINCT name) = 2
  )
GROUP BY b.name
ORDER BY total DESC, b.name;
