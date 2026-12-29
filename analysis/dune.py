#!/usr/bin/env python3
"""The tables and the figure for the DUNE DG test, like those for the solver.

Usage:
    python analysis/dune.py

In the same order as in the thesis, with the script for the solver's version:

    dune_runtime_variation   runtime_variation.py, with end time T instead of n
    dune_cpu_variation       cpu_variation.py
    dune_cpu_spread          runtime_variation.py
    dune_normalization       anchor_normalization.py
    dune_normalized_by_cpu   normalized_by_cpu.py (figure)
    dune_spread_across       anchor_normalization.py
    dune_memcopy_*           memcopy_comparison.py
    dune_matmul_*            only here: matmul on all cores or on one thread

The target is test_dg_euler_sod (2D Euler, Sod problem, T=0.1). It runs in its
own CI job (dunetests.yml), and the anchors are the ones measured in that job.

Collected since 11 Dec, with only one job per workflow run, so there are far
fewer runs than for the solver. Some CPU models have fewer than 10. No --trim:
the test has 5 rounds, too few to drop 10% at each end.
"""

import pandas as pd

import anchor_normalization as anchors
import memcopy_comparison as memcopy
from data import load_query
from latex import STATISTICS_COLUMNS, write_table
from normalized_by_cpu import write_figure
from runtime_variation import CPU_SPREAD_COLUMNS, ENVIRONMENTS
from steps import (
    combine,
    describe,
    label_cpus,
    normalize,
    parse_args,
    spread_across_models,
    summarize_normalized,
)

TARGET = "test_dg_euler_sod"
# Test -> end time T. The shorter one is also meant as a DUNE-side anchor.
END_TIMES = {"test_anchor_dg_euler_sod": 0.01, TARGET: 0.1}

# One decimal for the means, which are over 100
NORMALIZATION_COLUMNS = {
    column: (heading, "{:.1f}" if column.endswith("_mean") else number_format)
    for column, (heading, number_format) in anchors.LATEX_COLUMNS.items()
}

# test_anchor_matmul_1thread has only been collected since 16 Dec
MATMUL_ANCHORS = {
    "all": "test_anchor_matmul",
    "one": "test_anchor_matmul_1thread",
    "memcopy": "test_anchor_memcopy",
}
MATMUL_HEADINGS = {
    "raw": "Runtime",
    "all": "All cores",
    "one": "One thread",
    "geo_all": "All cores",
    "geo_one": "One thread",
}
MATMUL_GROUPS = [(r"$/$ matmul", 2), (r"Geom.\ mean with memcopy", 2)]


def runtime_by_end_time(runs: pd.DataFrame) -> pd.DataFrame:
    runs = runs[runs["name"].isin(END_TIMES)]
    summary = describe(runs, ["ci_provider", "name"]).reset_index()
    summary["end_time"] = summary["name"].map(END_TIMES)
    summary = summary.sort_values(["ci_provider", "end_time"])
    summary["ci_provider"] = summary["ci_provider"].map(ENVIRONMENTS)
    return summary


def cpu_spread(by_model: pd.DataFrame) -> pd.DataFrame:
    """Slowest / fastest GitHub CPU model, from the per-model statistics."""
    github = by_model[~by_model["cpu"].str.startswith("Local baseline")]
    return pd.DataFrame(
        {
            "runs": [github["runs"].sum()],
            "cpu_models": [len(github)],
            "cpu_model_spread": [github["mean_s"].max() / github["mean_s"].min()],
        }
    )


def compare_matmul(runs: pd.DataFrame) -> pd.DataFrame:
    """Ratios to both matmul anchors, and their geometric means with memcopy."""
    normalized = normalize(runs, TARGET, MATMUL_ANCHORS)
    for version in ("all", "one"):
        normalized[f"geo_{version}"] = combine(normalized, [version, "memcopy"])["combined"]
    return normalized


def write(table: pd.DataFrame, columns: dict, name: str, **layout) -> None:
    print(f"\n{name}:")
    print(table[list(columns)].round(3).to_string(index=False))
    print(f"wrote {write_table(table, columns, name, **layout)}")


def write_comparison(normalized, headings: dict, name: str, groups: list) -> None:
    """CV per CPU model and spread across models, for the series in `headings`."""
    series = list(headings)
    print(f"\n{name}: {len(normalized)} runs")
    write(
        summarize_normalized(normalized, series),
        {
            "cpu": ("CPU model", None),
            "runs": ("Runs", "{:d}"),
            **{f"{s}_cv_pct": (headings[s], "{:.1f}") for s in series},
        },
        f"{name}_cv",
        last_rows_apart=1,
        header_groups=[("", 2 + len(series) - sum(n for _, n in groups)), *groups],
    )
    write(
        spread_across_models(normalized, series),
        {
            "measure": ("Spread", None),
            **{s: (headings[s], "{:.2f}") for s in series},
        },
        f"{name}_spread",
        header_groups=[("", 1 + len(series) - sum(n for _, n in groups)), *groups],
    )


def main() -> None:
    args = parse_args(__doc__)
    if args.trim:
        raise SystemExit("--trim is not supported here: the test has only 5 rounds")

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load: {len(runs)} rows")

    write(
        runtime_by_end_time(runs),
        {
            "ci_provider": ("Environment", None),
            "end_time": ("$T$", "{:.2f}"),
            **STATISTICS_COLUMNS,
        },
        "dune_runtime_variation",
    )

    target = runs[runs["name"] == TARGET]
    by_model = label_cpus(describe(target, ["ci_provider", "cpu_brand"]), sort_by="mean_s")
    write(
        by_model,
        {"cpu": ("CPU model", None), **STATISTICS_COLUMNS},
        "dune_cpu_variation",
        last_rows_apart=1,
    )
    write(cpu_spread(by_model), CPU_SPREAD_COLUMNS, "dune_cpu_spread")

    normalized = combine(normalize(runs, TARGET, anchors.ANCHORS), list(anchors.ANCHORS))
    write(
        summarize_normalized(normalized, anchors.SERIES),
        NORMALIZATION_COLUMNS,
        "dune_normalization",
        last_rows_apart=1,
        header_groups=anchors.HEADER_GROUPS,
    )
    # Wider axis than for the solver: memcopy goes up to 1.4 times the baseline
    write_figure(runs, TARGET, "dune_normalized_by_cpu", y_range=(0.42, 1.48))
    write(
        spread_across_models(normalized, anchors.SERIES),
        anchors.ACROSS_COLUMNS,
        "dune_spread_across",
    )

    write_comparison(
        normalize(runs, TARGET, memcopy.ANCHORS),
        memcopy.HEADINGS,
        "dune_memcopy",
        [memcopy.OPTIMIZED_GROUP],
    )
    write_comparison(compare_matmul(runs), MATMUL_HEADINGS, "dune_matmul", MATMUL_GROUPS)


if __name__ == "__main__":
    main()
