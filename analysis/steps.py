"""Analysis steps shared by the scripts in this directory."""

import argparse

import numpy as np
import pandas as pd

# The value analyzed: each run's mean over its timed rounds, in seconds.
VALUE = "mean_seconds"

# Short names for the table. A model that isn't listed keeps its full name.
CPU_NAMES = {
    "AMD EPYC 7763 64-Core Processor": "AMD EPYC 7763",
    "AMD EPYC 9V45 96-Core Processor": "AMD EPYC 9V45",
    "AMD EPYC 9V74 80-Core Processor": "AMD EPYC 9V74",
    "INTEL(R) XEON(R) PLATINUM 8573C": "Intel Xeon 8573C",
    "Intel(R) Xeon(R) 6973P-C": "Intel Xeon 6973P-C",
    "Intel(R) Xeon(R) 6975P-C": "Intel Xeon 6975P-C",
    "Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz": "Intel Xeon 8370C",
    "Intel(R) Core(TM) i5-7300HQ CPU @ 2.50GHz": "i5-7300HQ",
}


def trim_rounds(runs: pd.DataFrame, fraction: float) -> pd.DataFrame:
    """Drop the fastest and slowest `fraction` of the timed rounds WITHIN each run.

    No runs are dropped. At 10%, a test with 10 rounds keeps the middle 8, and one
    with 20 rounds the middle 16. The run's statistics are recalculated from the
    rounds that are left.
    """

    def middle(rounds: list[float]) -> np.ndarray:
        drop = int(len(rounds) * fraction + 1e-9)  # at each end, rounded down
        return np.sort(rounds)[drop : len(rounds) - drop]

    kept = runs["data_json"].map(middle)
    return runs.assign(
        rounds=kept.map(len),
        mean_seconds=kept.map(np.mean),
        median_seconds=kept.map(np.median),
        stddev_seconds=kept.map(lambda rounds: np.std(rounds, ddof=1)),
        min_seconds=kept.map(np.min),
        max_seconds=kept.map(np.max),
    ).drop(columns=["data_json", "iqr_seconds"])


def describe(runs: pd.DataFrame, group: list[str]) -> pd.DataFrame:
    """Statistics across runs, one row per group (the group is the index)."""
    summary = runs.groupby(group, dropna=False)[VALUE].agg(
        runs="count", min_s="min", max_s="max", mean_s="mean", std_s="std"
    )
    summary["cv_pct"] = 100 * summary["std_s"] / summary["mean_s"]
    # Slowest run / fastest run
    summary["spread"] = summary["max_s"] / summary["min_s"]
    return summary


def normalize(runs: pd.DataFrame, target: str, anchors: dict[str, str]) -> pd.DataFrame:
    """Divide the target's runtime by each anchor's runtime from the same run.

    `anchors` maps a short name to a test name. Returns one row per run, with the
    raw runtime in "raw" and each ratio in a column with the anchor's short name.
    Only runs that have the target and every anchor are kept, so that all columns
    describe the same runs.
    """
    tests = [target, *anchors.values()]
    wide = (
        runs[runs["name"].isin(tests)]
        .pivot(index=["run_id", "ci_provider", "cpu_brand"], columns="name", values=VALUE)
        .dropna(subset=tests)
    )
    result = pd.DataFrame({"raw": wide[target]})
    for short_name, test in anchors.items():
        result[short_name] = wide[target] / wide[test]
    return result.reset_index()


def combine(normalized: pd.DataFrame, anchors: list[str]) -> pd.DataFrame:
    """Add the geometric mean of the ratios to the given anchors, per run."""
    ratios = normalized[anchors]
    return normalized.assign(combined=ratios.prod(axis=1) ** (1 / len(anchors)))


def label_cpus(summary: pd.DataFrame, sort_by: str) -> pd.DataFrame:
    """Turn a (ci_provider, cpu_brand) index into a readable "cpu" column.

    GitHub models come first, sorted by `sort_by`, and the local baseline last.
    """
    summary = summary.reset_index()
    summary.insert(0, "cpu", summary["cpu_brand"].replace(CPU_NAMES))
    is_local = summary["ci_provider"] == "local"
    summary.loc[is_local, "cpu"] = "Local baseline (" + summary["cpu"] + ")"
    # "github" sorts before "local", so the baseline comes last
    summary = summary.sort_values(["ci_provider", sort_by])
    return summary.drop(columns=["ci_provider", "cpu_brand"])


def summarize_normalized(normalized: pd.DataFrame, series: list[str]) -> pd.DataFrame:
    """Mean, std, CV and spread of each series (a column from normalize) per CPU model."""
    groups = normalized.groupby(["ci_provider", "cpu_brand"], dropna=False)
    summary = pd.DataFrame({"runs": groups.size()})
    for name in series:
        summary[f"{name}_mean"] = groups[name].mean()
        summary[f"{name}_std"] = groups[name].std()
        summary[f"{name}_cv_pct"] = (
            100 * summary[f"{name}_std"] / summary[f"{name}_mean"]
        )
        summary[f"{name}_spread"] = groups[name].max() / groups[name].min()
    return label_cpus(summary, sort_by="raw_mean")


def spread_within_models(normalized: pd.DataFrame, series: list[str]) -> pd.DataFrame:
    """Highest / lowest run for each GitHub CPU model, sorted like the other tables."""
    github = normalized[normalized["ci_provider"] == "github"]
    groups = github.groupby(["ci_provider", "cpu_brand"], dropna=False)
    spread = groups[series].max() / groups[series].min()
    spread.insert(0, "runs", groups.size())
    spread["order"] = groups["raw"].mean()
    return label_cpus(spread, sort_by="order").drop(columns="order")


def spread_across_models(normalized: pd.DataFrame, series: list[str]) -> pd.DataFrame:
    """Highest / lowest over all GitHub runs, and between the per-model means."""
    github = normalized[normalized["ci_provider"] == "github"]
    means = github.groupby("cpu_brand", dropna=False)[series].mean()
    return pd.DataFrame(
        [
            {"measure": "Between all runs", **(github[series].max() / github[series].min())},
            {"measure": "Between CPU model means", **(means.max() / means.min())},
        ]
    )


def _trim_fraction(text: str) -> float:
    value = float(text)
    if not 0 <= value < 0.5:
        raise argparse.ArgumentTypeError("must be at least 0 and below 0.5")
    return value


def _utc_time(text: str) -> pd.Timestamp:
    try:
        time = pd.Timestamp(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
    return time.tz_localize("UTC") if time.tzinfo is None else time


def parse_args(description: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=description, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--trim",
        type=_trim_fraction,
        default=0.0,
        metavar="FRACTION",
        help="fraction of timed rounds to drop at EACH end of every run (default: 0)",
    )
    parser.add_argument(
        "--until",
        type=_utc_time,
        metavar="TIME",
        help="only use runs ingested before this time, in UTC, e.g. 2026-12-28T18:00",
    )
    return parser.parse_args()
