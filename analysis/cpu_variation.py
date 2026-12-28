#!/usr/bin/env python3
"""How much the n=301 solver runtime varies within each CPU model.

Usage:
    python analysis/cpu_variation.py              # all clean runs
    python analysis/cpu_variation.py --trim 0.10  # drop top and bottom 10%

Same steps as runtime_variation.py, but with one row per CPU model: the GitHub
ones sorted from fastest to slowest mean, then the local baseline, set apart by
a line in the LaTeX table.
"""

import pandas as pd

from data import load_query
from latex import STATISTICS_COLUMNS, write_table
from steps import describe, parse_args, trim

TEST = "test_process_data_large"  # n=301

LATEX_COLUMNS = {"cpu": ("CPU model", None), **STATISTICS_COLUMNS}

# Short names for the table. A model that isn't listed keeps its full name.
CPU_NAMES = {
    "AMD EPYC 7763 64-Core Processor": "AMD EPYC 7763",
    "AMD EPYC 9V45 96-Core Processor": "AMD EPYC 9V45",
    "AMD EPYC 9V74 80-Core Processor": "AMD EPYC 9V74",
    "INTEL(R) XEON(R) PLATINUM 8573C": "Intel Xeon 8573C",
    "Intel(R) Xeon(R) 6973P-C": "Intel Xeon 6973P-C",
    "Intel(R) Xeon(R) 6975P-C": "Intel Xeon 6975P-C",
    "Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz": "Intel Xeon 8370C",
    "Intel(R) Core(TM) i5-7300HQ CPU @ 2.50GHz": "Intel Core i5-7300HQ",
}


def select_runs(runs: pd.DataFrame) -> pd.DataFrame:
    return runs[runs["name"] == TEST]


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    summary = describe(runs, ["ci_provider", "cpu_brand"]).reset_index()
    summary.insert(0, "cpu", summary["cpu_brand"].replace(CPU_NAMES))
    is_local = summary["ci_provider"] == "local"
    summary.loc[is_local, "cpu"] = "Local baseline (" + summary["cpu"] + ")"
    # "github" sorts before "local", so the baseline comes last
    summary = summary.sort_values(["ci_provider", "mean_s"])
    return summary.drop(columns=["ci_provider", "cpu_brand"])


def main() -> None:
    args = parse_args(__doc__)

    runs = load_query("clean_benchmarks.sql")
    print(f"load:   {len(runs)} rows")

    runs = select_runs(runs)
    print(f"select: {len(runs)} rows")

    if args.trim:
        runs = trim(runs, args.trim)
        print(f"trim:   {len(runs)} rows ({args.trim:.0%} off each end)")

    summary = summarize(runs)
    print()
    print(summary.round(4).to_string(index=False))

    path = write_table(
        summary, LATEX_COLUMNS, "cpu_variation", args.trim, rule_above_last_row=True
    )
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
