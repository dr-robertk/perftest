"""Analysis steps shared by the scripts in this directory."""

import argparse

import pandas as pd

# The value analyzed: each run's mean over its timed rounds, in seconds.
VALUE = "mean_seconds"

# Trimming is done within each CPU model. Trimming a whole test at once would
# mostly remove the fastest and slowest CPU models, not unusual runs.
TRIM_GROUP = ["ci_provider", "name", "grid_n", "cpu_brand"]


def trim(runs: pd.DataFrame, fraction: float) -> pd.DataFrame:
    """Drop the fastest and slowest `fraction` of runs in each TRIM_GROUP.

    The number dropped at each end is rounded down, so at 10% a CPU model with
    fewer than 10 runs keeps them all.
    """
    by_model = runs.groupby(TRIM_GROUP, dropna=False)[VALUE]
    position = by_model.rank(method="first")  # 1 = fastest
    size = by_model.transform("size")
    drop = (size * fraction).astype(int)
    return runs[(position > drop) & (position <= size - drop)]


def describe(runs: pd.DataFrame, group: list[str]) -> pd.DataFrame:
    """Statistics across runs, one row per group (the group is the index)."""
    summary = runs.groupby(group, dropna=False)[VALUE].agg(
        runs="count", min_s="min", max_s="max", mean_s="mean", std_s="std"
    )
    summary["cv_pct"] = 100 * summary["std_s"] / summary["mean_s"]
    # Slowest run / fastest run
    summary["spread"] = summary["max_s"] / summary["min_s"]
    return summary


def _trim_fraction(text: str) -> float:
    value = float(text)
    if not 0 <= value < 0.5:
        raise argparse.ArgumentTypeError("must be at least 0 and below 0.5")
    return value


def parse_args(description: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=description, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--trim",
        type=_trim_fraction,
        default=0.0,
        metavar="FRACTION",
        help="fraction of runs to drop at EACH end, per CPU model (default: 0)",
    )
    return parser.parse_args()
