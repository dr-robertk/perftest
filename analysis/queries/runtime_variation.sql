-- How much the solver runtimes vary from run to run, per test. Read-only.
--
-- Each run contributes one value: its mean over the timed rounds
-- (mean_seconds). All statistics below are across runs, in seconds.
--   std_s            sample standard deviation
--   cv_pct           std as % of the mean, comparable between grid sizes
--   spread           slowest run / fastest run
--   cpu_model_spread slowest / fastest CPU model, comparing per-model means
--                    (the "between-model spread" in the Findings artifact)
-- GitHub and the local baseline are separate: pooling them would mix shared
-- runners with a single dedicated laptop.
--
-- Uses the same exclusions as clean_benchmarks.sql; keep them in sync.
WITH clean AS (
    SELECT r.ci_provider, r.cpu_brand, b.name, b.grid_n, b.mean_seconds
    FROM benchmarks b
    JOIN runs r ON r.id = b.run_id
    WHERE b.name IN (
            'test_process_data',
            'test_process_data_large',
            'test_process_data_extra_large'
          )
      AND COALESCE(r.cpu_brand, '') NOT LIKE 'Apple%'
      AND r.python_version LIKE '3.14.%'
      AND b.grid_n IS DISTINCT FROM 601  -- keeps NULL (anchors)
      AND r.ci_run_id IS DISTINCT FROM '45531054982-replica-2'  -- blacklisted
      AND r.id IN (  -- only runs with both anchors
          SELECT run_id FROM benchmarks
          WHERE name IN ('test_anchor_matmul', 'test_anchor_memcopy')
          GROUP BY run_id HAVING COUNT(DISTINCT name) = 2
      )
),
per_model AS (
    SELECT ci_provider, name, grid_n, AVG(mean_seconds) AS model_mean
    FROM clean
    GROUP BY ci_provider, name, grid_n, cpu_brand
),
model_spread AS (
    SELECT ci_provider, name, grid_n,
           COUNT(*) AS cpu_models,
           MAX(model_mean) / MIN(model_mean) AS cpu_model_spread
    FROM per_model
    GROUP BY ci_provider, name, grid_n
)
SELECT
    c.ci_provider,
    c.name,
    c.grid_n,
    COUNT(*) AS runs,
    ROUND(MIN(c.mean_seconds)::numeric, 4) AS min_s,
    ROUND(MAX(c.mean_seconds)::numeric, 4) AS max_s,
    ROUND(AVG(c.mean_seconds)::numeric, 4) AS mean_s,
    ROUND(STDDEV_SAMP(c.mean_seconds)::numeric, 4) AS std_s,
    ROUND((100 * STDDEV_SAMP(c.mean_seconds) / AVG(c.mean_seconds))::numeric, 1) AS cv_pct,
    ROUND((MAX(c.mean_seconds) / MIN(c.mean_seconds))::numeric, 2) AS spread,
    m.cpu_models,
    ROUND(m.cpu_model_spread::numeric, 2) AS cpu_model_spread
FROM clean c
JOIN model_spread m
  ON m.ci_provider = c.ci_provider
 AND m.name = c.name
 AND m.grid_n IS NOT DISTINCT FROM c.grid_n
GROUP BY c.ci_provider, c.name, c.grid_n, m.cpu_models, m.cpu_model_spread
ORDER BY c.ci_provider, c.grid_n;
