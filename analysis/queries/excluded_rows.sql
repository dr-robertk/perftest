-- Audit: how much the exclusions remove, and why. Read-only.
-- 'unknown commit' applies only to clean_benchmarks_with_commit.sql; the
-- other reasons apply to both datasets. Each row is counted under the first
-- reason that matches.
SELECT
    reason,
    COUNT(*) AS benchmark_rows,
    COUNT(DISTINCT run_id) AS runs,
    MIN(ingested_at) AS first_seen,
    MAX(ingested_at) AS last_seen
FROM (
    SELECT
        b.run_id,
        r.ingested_at,
        CASE
            WHEN b.name = 'test_dune_dg_euler_sod' THEN 'dead test name'
            WHEN r.cpu_brand LIKE 'Apple%' THEN 'dropped macOS leg'
            WHEN r.python_version IS NULL OR r.python_version NOT LIKE '3.14.%' THEN 'python not 3.14'
            WHEN b.grid_n = 601 THEN 'old grid size n=601'
            WHEN r.ci_run_id = '45531054982-replica-2' THEN 'blacklisted run'
            WHEN b.run_id NOT IN (
                SELECT run_id FROM benchmarks
                WHERE name IN ('test_anchor_matmul', 'test_anchor_memcopy')
                GROUP BY run_id HAVING COUNT(DISTINCT name) = 2
            ) THEN 'run without both anchors'
            WHEN r.commit_sha IS NULL OR r.commit_sha = 'unknown' THEN 'unknown commit'
        END AS reason
    FROM benchmarks b
    JOIN runs r ON r.id = b.run_id
) t
WHERE reason IS NOT NULL
GROUP BY reason
ORDER BY reason;
