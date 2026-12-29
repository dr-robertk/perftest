-- How the n=301 solver's time is divided, from test_process_data_large_parts
-- (since 28 Dec). Seconds per solve, one row per run. Read-only.
--   solve_seconds  sparse solve (SuperLU)
--   build_seconds  assembling the sparse matrix
SELECT
    r.id AS run_id,
    r.ingested_at,
    r.ci_provider,
    r.cpu_brand,
    b.mean_seconds,
    (b.extra_info_json->>'solve_seconds')::float AS solve_seconds,
    (b.extra_info_json->>'build_seconds')::float AS build_seconds
FROM benchmarks b
JOIN runs r ON r.id = b.run_id
WHERE b.name = 'test_process_data_large_parts'
ORDER BY r.ingested_at, r.id;
