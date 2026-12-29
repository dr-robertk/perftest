#!/usr/bin/env python3
"""Why the optimized memcopy anchor normalizes the n=301 solver worse.

Usage:
    python analysis/memcopy_split.py
    python analysis/memcopy_split.py --parts-until 2026-12-29T12:00

The original anchor's time in each run is split in two:

    triad   the optimized anchor's time in the same run: only the arithmetic
    rest    original - triad: mostly random numbers and memory allocation

This is approximate, since the two anchors do the arithmetic in slightly
different ways. Uses the same runs as memcopy_comparison.py. Writes
memcopy_split (per CPU model), memcopy_split_effect (how each part normalizes
the solver) and solver_parts (where the solver's own time goes).

solver_parts comes from a test added on 28 Dec, so it has its own --parts-until.
"""

import argparse
import sys

import pandas as pd

import memcopy_comparison as memcopy
from data import load_query
from latex import write_table
from steps import _utc_time, label_cpus, normalize, parse_args

PARTS = {
    "original": "Original anchor",
    "triad": "Triad only",
    "rest": "Everything else",
}


def split(runs: pd.DataFrame) -> pd.DataFrame:
    """One row per GitHub run, in seconds."""
    ratios = normalize(runs, memcopy.TARGET, memcopy.ANCHORS)
    ratios = ratios[ratios["ci_provider"] == "github"]
    result = ratios[["ci_provider", "cpu_brand"]].copy()
    result["solver"] = ratios["raw"]
    result["original"] = ratios["raw"] / ratios["memcopy"]
    result["triad"] = ratios["raw"] / ratios["opt10"]
    result["rest"] = result["original"] - result["triad"]
    return result


def per_model(seconds: pd.DataFrame) -> pd.DataFrame:
    groups = seconds.groupby(["ci_provider", "cpu_brand"])
    columns = ["solver", *PARTS]
    table = groups[columns].mean()
    table["share"] = 100 * table["triad"] / table["original"]
    table.insert(0, "runs", groups.size())
    table = label_cpus(table, sort_by="solver")
    ratio = {column: table[column].max() / table[column].min() for column in columns}
    # As text, since the last row has no unit and leaves two cells empty
    formats = {"runs": "{:d}", "solver": "{:.2f}", "share": "{:.0f}"}
    for column in ["runs", "share", *columns]:
        table[column] = table[column].map(formats.get(column, "{:.3f}").format)
    last = {"cpu": "Highest / lowest", "runs": "", "share": ""}
    last |= {column: f"{value:.2f}" for column, value in ratio.items()}
    return pd.concat([table, pd.DataFrame([last])], ignore_index=True)


def effect(seconds: pd.DataFrame) -> pd.DataFrame:
    """How well each part follows the solver across the CPU model means."""
    means = seconds.groupby("cpu_brand")[["solver", *PARTS]].mean()
    rows = []
    for part, label in PARTS.items():
        normalized = (seconds["solver"] / seconds[part]).groupby(seconds["cpu_brand"]).mean()
        rows.append(
            {
                "part": label,
                "correlation": means["solver"].corr(means[part]),
                "spread": normalized.max() / normalized.min(),
            }
        )
    none = means["solver"].max() / means["solver"].min()
    rows.insert(0, {"part": "No normalization", "correlation": None, "spread": none})
    table = pd.DataFrame(rows)
    table["correlation"] = [
        "--" if pd.isna(value) else f"{value:.2f}" for value in table["correlation"]
    ]
    return table


def solver_parts(runs: pd.DataFrame) -> pd.DataFrame:
    runs = runs[runs["ci_provider"] == "github"]
    solve, build, total = (
        runs[column] for column in ("solve_seconds", "build_seconds", "mean_seconds")
    )
    parts = {
        "Sparse solve (SuperLU)": solve,
        "Matrix assembly": build,
        "Other": total - solve - build,
        "Whole solver": total,
    }
    return pd.DataFrame(
        [
            {"part": part, "seconds": s.mean(), "share": 100 * (s / total).mean()}
            for part, s in parts.items()
        ]
    )


def write(table: pd.DataFrame, columns: dict, name: str, last_rows_apart: int = 0) -> None:
    print(f"\n{name}:")
    print(table[list(columns)].to_string(index=False))
    print(f"wrote {write_table(table, columns, name, last_rows_apart=last_rows_apart)}")


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--parts-until", type=_utc_time)
    own, others = parser.parse_known_args()
    command, sys.argv = sys.argv, [sys.argv[0], *others]
    args = parse_args(__doc__)
    sys.argv = command  # the tables record the full command
    if args.trim:
        raise SystemExit("--trim is not supported here")

    seconds = split(load_query("clean_benchmarks.sql", args.until))
    print(f"split: {len(seconds)} GitHub runs with the solver and all memcopy anchors")
    write(
        per_model(seconds),
        {
            "cpu": ("CPU model", None),
            "runs": ("Runs", None),
            "solver": ("Solver (s)", None),
            "original": ("Original (s)", None),
            "triad": ("Triad (s)", None),
            "rest": ("Rest (s)", None),
            "share": (r"Triad share (\%)", None),
        },
        "memcopy_split",
        last_rows_apart=1,
    )
    write(
        effect(seconds),
        {
            "part": ("Solver divided by", None),
            "correlation": ("Correlation with solver", None),
            "spread": ("Spread", "{:.2f}"),
        },
        "memcopy_split_effect",
    )

    parts = load_query("solver_parts.sql", own.parts_until)
    github = parts[parts["ci_provider"] == "github"]
    print(f"\nparts: {len(github)} GitHub runs, {github['cpu_brand'].nunique()} CPU models")
    write(
        solver_parts(parts),
        {
            "part": ("Part", None),
            "seconds": ("Time (s)", "{:.2f}"),
            "share": (r"Share (\%)", "{:.0f}"),
        },
        "solver_parts",
        last_rows_apart=1,
    )


if __name__ == "__main__":
    main()
