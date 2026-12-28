#!/usr/bin/env python3
"""The n=301 solver runtime divided by the anchors, per CPU model.

Usage:
    python analysis/anchor_normalization.py

Steps (see main):

    load         clean_benchmarks.sql, one row per test per run
    normalize    one row per run: raw runtime and runtime / anchor
    combine      add the geometric mean of the normalized runtimes
    summarize    mean, std and CV per CPU model, for raw and each anchor
    spread_*     highest / lowest value, within and across CPU models
    write_table  LaTeX tables in analysis/tables/: anchor_normalization (mean
                 and CV), anchor_spread_within and anchor_spread_across

A normalized runtime has no unit, and its size depends on the anchor. Compare
columns through the CV and the spread between CPU models, which are printed.
"""

import pandas as pd

from data import load_query
from latex import write_table
from steps import label_cpus, normalize

TARGET = "test_process_data_large"  # n=301

# test_anchor_matmul uses all cores. Change it to test_anchor_matmul_1thread for
# the single-threaded variant, which has only been collected since 16 Dec.
ANCHORS = {
    "matmul": "test_anchor_matmul",
    "memcopy": "test_anchor_memcopy",
}

SERIES = ["raw", *ANCHORS, "combined"]

LATEX_COLUMNS = {
    "cpu": ("CPU model", None),
    "runs": ("Runs", "{:d}"),
    "raw_mean": ("Mean", "{:.2f}"),
    "raw_cv_pct": (r"CV (\%)", "{:.1f}"),
    "matmul_mean": ("Mean", "{:.2f}"),
    "matmul_cv_pct": (r"CV (\%)", "{:.1f}"),
    "memcopy_mean": ("Mean", "{:.2f}"),
    "memcopy_cv_pct": (r"CV (\%)", "{:.1f}"),
    "combined_mean": ("Mean", "{:.2f}"),
    "combined_cv_pct": (r"CV (\%)", "{:.1f}"),
}
HEADER_GROUPS = [
    ("", 2),
    ("Runtime (s)", 2),
    (r"$/$ matmul", 2),
    (r"$/$ memcopy", 2),
    ("Geom.\\ mean", 2),
]

SPREAD_COLUMNS = {
    "raw": ("Runtime", "{:.2f}"),
    "matmul": (r"$/$ matmul", "{:.2f}"),
    "memcopy": (r"$/$ memcopy", "{:.2f}"),
    "combined": (r"Geom.\ mean", "{:.2f}"),
}
WITHIN_COLUMNS = {
    "cpu": ("CPU model", None),
    "runs": ("Runs", "{:d}"),
    **SPREAD_COLUMNS,
}
ACROSS_COLUMNS = {"measure": ("Spread", None), **SPREAD_COLUMNS}


def combine(normalized: pd.DataFrame) -> pd.DataFrame:
    """Add the geometric mean of the ratios to all anchors, per run."""
    ratios = normalized[list(ANCHORS)]
    return normalized.assign(combined=ratios.prod(axis=1) ** (1 / len(ANCHORS)))


def summarize(normalized: pd.DataFrame) -> pd.DataFrame:
    groups = normalized.groupby(["ci_provider", "cpu_brand"], dropna=False)
    summary = pd.DataFrame({"runs": groups.size()})
    for series in SERIES:
        summary[f"{series}_mean"] = groups[series].mean()
        summary[f"{series}_std"] = groups[series].std()
        summary[f"{series}_cv_pct"] = (
            100 * summary[f"{series}_std"] / summary[f"{series}_mean"]
        )
    return label_cpus(summary, sort_by="raw_mean")


def spread_within_models(normalized: pd.DataFrame) -> pd.DataFrame:
    """Highest / lowest run for each GitHub CPU model, sorted like the other tables."""
    github = normalized[normalized["ci_provider"] == "github"]
    groups = github.groupby(["ci_provider", "cpu_brand"], dropna=False)
    spread = groups[SERIES].max() / groups[SERIES].min()
    spread.insert(0, "runs", groups.size())
    spread["order"] = groups["raw"].mean()
    return label_cpus(spread, sort_by="order").drop(columns="order")


def spread_across_models(normalized: pd.DataFrame) -> pd.DataFrame:
    """Highest / lowest over all GitHub runs, and between the per-model means."""
    github = normalized[normalized["ci_provider"] == "github"]
    means = github.groupby("cpu_brand", dropna=False)[SERIES].mean()
    return pd.DataFrame(
        [
            {"measure": "Between all runs", **(github[SERIES].max() / github[SERIES].min())},
            {"measure": "Between CPU model means", **(means.max() / means.min())},
        ]
    )


def main() -> None:
    runs = load_query("clean_benchmarks.sql")
    print(f"load:      {len(runs)} rows")

    normalized = normalize(runs, TARGET, ANCHORS)
    print(f"normalize: {len(normalized)} runs with the target and all anchors")

    normalized = combine(normalized)

    summary = summarize(normalized)
    print()
    print(summary.round(3).to_string(index=False))

    within = spread_within_models(normalized)
    print("\nSpread (highest / lowest) within each GitHub CPU model:")
    print(within.round(3).to_string(index=False))

    across = spread_across_models(normalized)
    print("\nSpread across all GitHub CPU models:")
    print(across.round(3).to_string(index=False))

    path = write_table(
        summary,
        LATEX_COLUMNS,
        "anchor_normalization",
        last_rows_apart=1,
        header_groups=HEADER_GROUPS,
    )
    print(f"\nwrote {path}")
    path = write_table(within, WITHIN_COLUMNS, "anchor_spread_within")
    print(f"wrote {path}")
    path = write_table(across, ACROSS_COLUMNS, "anchor_spread_across")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
