#!/usr/bin/env python3
"""The n=301 solver runtime divided by the anchors, per CPU model.

Usage:
    python analysis/anchor_normalization.py              # all timed rounds
    python analysis/anchor_normalization.py --trim 0.10  # drop 10% of each run's rounds at each end

--trim is applied to the rounds of every test, anchors included, before
normalizing. It never removes a run.

Steps (see main):

    load         clean_benchmarks.sql, one row per test per run
    trim         optional: drop the fastest and slowest rounds in each run
    normalize    one row per run: raw runtime and runtime / anchor
    combine      add the geometric mean of the normalized runtimes
    summarize    mean, std, CV and spread per CPU model, for raw and each anchor
    spread       highest / lowest value across CPU models
    write_table  LaTeX tables in analysis/tables/: anchor_normalization (mean,
                 CV and spread) and anchor_spread_across

A normalized runtime has no unit, and its size depends on the anchor. Compare
columns through the CV and the spread between CPU models, which are printed.
"""

from data import load_query
from latex import write_table
from steps import (
    combine,
    normalize,
    parse_args,
    spread_across_models,
    summarize_normalized,
    trim_rounds,
)

TARGET = "test_process_data_large"  # n=301

# test_anchor_matmul uses all cores. Change it to test_anchor_matmul_1thread for
# the single-threaded variant, which has only been collected since 16 Dec.
ANCHORS = {
    "matmul": "test_anchor_matmul",
    "memcopy": "test_anchor_memcopy",
}

SERIES = ["raw", *ANCHORS, "combined"]

HEADINGS = {
    "raw": "Runtime (s)",
    "matmul": r"$/$ matmul",
    "memcopy": r"$/$ memcopy",
    "combined": r"Geom.\ mean",
}

LATEX_COLUMNS = {"cpu": ("CPU model", None), "runs": ("Runs", "{:d}")}
for _name in SERIES:
    LATEX_COLUMNS[f"{_name}_mean"] = ("Mean", "{:.2f}")
    # In percent. The caption says so, since "CV (%)" makes the table too wide.
    LATEX_COLUMNS[f"{_name}_cv_pct"] = ("CV", "{:.1f}")
    LATEX_COLUMNS[f"{_name}_spread"] = ("Spread", "{:.2f}")
HEADER_GROUPS = [("", 2), *((HEADINGS[name], 3) for name in SERIES)]

SPREAD_COLUMNS = {
    "raw": ("Runtime", "{:.2f}"),
    "matmul": (r"$/$ matmul", "{:.2f}"),
    "memcopy": (r"$/$ memcopy", "{:.2f}"),
    "combined": (r"Geom.\ mean", "{:.2f}"),
}
ACROSS_COLUMNS = {"measure": ("Spread", None), **SPREAD_COLUMNS}


def main() -> None:
    args = parse_args(__doc__)

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load:      {len(runs)} rows")

    if args.trim:
        runs = trim_rounds(runs, args.trim)
        print(f"trim:      {len(runs)} rows, {args.trim:.0%} of the rounds off each end")

    normalized = normalize(runs, TARGET, ANCHORS)
    print(f"normalize: {len(normalized)} runs with the target and all anchors")

    normalized = combine(normalized, list(ANCHORS))

    summary = summarize_normalized(normalized, SERIES)
    print()
    print(summary.round(3).to_string(index=False))

    across = spread_across_models(normalized, SERIES)
    print("\nSpread across all GitHub CPU models:")
    print(across.round(3).to_string(index=False))

    path = write_table(
        summary,
        LATEX_COLUMNS,
        "anchor_normalization",
        args.trim,
        last_rows_apart=1,
        header_groups=HEADER_GROUPS,
    )
    print(f"\nwrote {path}")
    path = write_table(across, ACROSS_COLUMNS, "anchor_spread_across", args.trim)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
