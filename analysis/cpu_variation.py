#!/usr/bin/env python3
"""How much the n=301 solver runtime varies within each CPU model.

Usage:
    python analysis/cpu_variation.py              # all timed rounds
    python analysis/cpu_variation.py --trim 0.10  # drop 10% of each run's rounds at each end

Same steps as runtime_variation.py, but with one row per CPU model: the GitHub
ones sorted from fastest to slowest mean, then the local baseline, set apart by
a line in the LaTeX table.
"""

import pandas as pd

from data import load_query
from latex import STATISTICS_COLUMNS, write_table
from steps import describe, label_cpus, parse_args, trim_rounds

TEST = "test_process_data_large"  # n=301

LATEX_COLUMNS = {"cpu": ("CPU model", None), **STATISTICS_COLUMNS}


def select_runs(runs: pd.DataFrame) -> pd.DataFrame:
    return runs[runs["name"] == TEST]


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    return label_cpus(describe(runs, ["ci_provider", "cpu_brand"]), sort_by="mean_s")


def main() -> None:
    args = parse_args(__doc__)

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load:   {len(runs)} rows")

    runs = select_runs(runs)
    print(f"select: {len(runs)} rows")

    if args.trim:
        runs = trim_rounds(runs, args.trim)
        print(f"trim:   {len(runs)} rows, {args.trim:.0%} of the rounds off each end")

    summary = summarize(runs)
    print()
    print(summary.round(4).to_string(index=False))

    path = write_table(
        summary, LATEX_COLUMNS, "cpu_variation", args.trim, last_rows_apart=1
    )
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
