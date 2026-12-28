"""Analysis steps shared by the scripts in this directory."""

import argparse

import pandas as pd

# The value analyzed: each run's mean over its timed rounds, in seconds.
VALUE = "mean_seconds"

# Trimming is done within each CPU model. Trimming a whole test at once would
# mostly remove the fastest and slowest CPU models, not unusual runs.
TRIM_GROUP = ["ci_provider", "name", "grid_n", "cpu_brand"]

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
    """Mean, std and CV of each series (a column from normalize) per CPU model."""
    groups = normalized.groupby(["ci_provider", "cpu_brand"], dropna=False)
    summary = pd.DataFrame({"runs": groups.size()})
    for name in series:
        summary[f"{name}_mean"] = groups[name].mean()
        summary[f"{name}_std"] = groups[name].std()
        summary[f"{name}_cv_pct"] = (
            100 * summary[f"{name}_std"] / summary[f"{name}_mean"]
        )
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
