#!/usr/bin/env python3
"""How much the solver runtimes vary from run to run, per test.

Usage:
    python analysis/runtime_variation.py              # all timed rounds
    python analysis/runtime_variation.py --trim 0.10  # drop 10% of each run's rounds at each end

The data goes through one function per step (see main):

    load         clean_benchmarks.sql, one row per test per run
    select       keep the solver tests
    trim         optional: drop the fastest and slowest rounds in each run
    summarize    one row of statistics per test
    write_table  LaTeX tables in analysis/tables/: runtime_variation (all
                 statistics) and cpu_spread (between CPU models, GitHub n=301)

Every step up to summarize takes and returns a DataFrame, so a step can be added,
removed or inspected without touching the others. Which rows count as clean is
decided in queries/clean_benchmarks.sql, not here. Steps shared with other
scripts are in steps.py and latex.py.
"""

import pandas as pd

from data import load_query
from latex import STATISTICS_COLUMNS, write_table
from steps import VALUE, describe, parse_args, trim_rounds

TESTS = [
    "test_process_data",
    "test_process_data_large",
    "test_process_data_extra_large",
]

# One result row per combination of these. GitHub and local are never pooled.
GROUP = ["ci_provider", "name", "grid_n"]

VARIATION_COLUMNS = {
    "ci_provider": ("Environment", None),
    "grid_n": ("$n$", "{:.0f}"),
    **STATISTICS_COLUMNS,
}

CPU_SPREAD_TEST = "test_process_data_large"  # n=301
CPU_SPREAD_COLUMNS = {
    "runs": ("Runs", "{:d}"),
    "cpu_models": ("CPU models", "{:d}"),
    "cpu_model_spread": ("CPU spread", "{:.2f}"),
}

ENVIRONMENTS = {"github": "GitHub", "local": "Local"}


def select_tests(runs: pd.DataFrame) -> pd.DataFrame:
    return runs[runs["name"].isin(TESTS)]


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    """Same statistics as queries/runtime_variation.sql."""
    summary = describe(runs, GROUP)

    # Slowest CPU model / fastest CPU model, comparing per-model means
    model_means = runs.groupby(GROUP + ["cpu_brand"], dropna=False)[VALUE].mean()
    by_test = model_means.groupby(GROUP)
    summary["cpu_models"] = by_test.count()
    summary["cpu_model_spread"] = by_test.max() / by_test.min()

    return summary.reset_index().sort_values(["ci_provider", "grid_n"])


def main() -> None:
    args = parse_args(__doc__)

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load:   {len(runs)} rows")

    runs = select_tests(runs)
    print(f"select: {len(runs)} rows")

    if args.trim:
        runs = trim_rounds(runs, args.trim)
        print(f"trim:   {len(runs)} rows, {args.trim:.0%} of the rounds off each end")

    summary = summarize(runs)
    print()
    print(summary.round(4).to_string(index=False))

    table = summary.assign(ci_provider=summary["ci_provider"].map(ENVIRONMENTS))
    path = write_table(table, VARIATION_COLUMNS, "runtime_variation", args.trim)
    print(f"\nwrote {path}")

    # The local baseline is a single CPU, so it has no spread between models
    cpu_spread = summary[
        (summary["ci_provider"] == "github") & (summary["name"] == CPU_SPREAD_TEST)
    ]
    path = write_table(cpu_spread, CPU_SPREAD_COLUMNS, "cpu_spread", args.trim)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
