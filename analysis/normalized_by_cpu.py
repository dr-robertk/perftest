#!/usr/bin/env python3
"""Figure: the n=301 runtime on each GitHub CPU model, raw and normalized.

Usage:
    python analysis/normalized_by_cpu.py              # all timed rounds
    python analysis/normalized_by_cpu.py --trim 0.10  # drop 10% of each run's rounds at each end

The same runs and numbers as the anchor_normalization table. One panel each
for the raw runtime, each anchor and the geometric mean of the two, since the
size of a normalized runtime depends on the anchor. Points are means, bars are +-CV (one standard deviation between runs, not a confidence
interval for the mean), and the dashed line is the mean on the local baseline.

Every value is divided by the local baseline's mean in the same panel, so the
baseline is 1 and all panels have the same y-axis. The band goes from the lowest
to the highest CPU model mean, and its max / min is the spread between CPU model
means in the anchor_spread_across table. Writes analysis/figures/normalized_by_cpu.pdf.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

from anchor_normalization import ANCHORS, SERIES, TARGET
from data import load_query
from steps import combine, normalize, parse_args, summarize_normalized, trim_rounds

FIGURES = Path(__file__).resolve().parent / "figures"

# The CPU models are ordered by the mean of this series, from longest to shortest.
# "raw" is the runtime.
SORT_BY = "raw"
# Panels from top to bottom: title, unit, color
PANELS = {
    "raw": ("Runtime", " s", "#0b0b0b"),
    "memcopy": ("Runtime / memcopy", "", "#257de0"),
    "matmul": ("Runtime / matmul", "", "#f47230"),
    "combined": ("Geometric mean of the two", "", "#00b894"),
}
# Limits of the y-axes, where 1 is the baseline
Y_RANGE = (0.47, 1.18)

INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e1e0d9"


def draw(github, baseline, y_range):
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["TeX Gyre Termes", "Nimbus Roman", "Times New Roman"],
            "font.size": 9,
            "pdf.fonttype": 3,
            "text.color": INK,
            "axes.labelcolor": INK,
            "xtick.color": INK,
            "ytick.color": MUTED,
        }
    )
    figure, axes = plt.subplots(
        len(PANELS), 1, sharex=True, sharey=True, figsize=(6.3, 7.9), layout="constrained"
    )
    x = range(len(github))
    for axis, (series, (title, unit, color)) in zip(axes, PANELS.items()):
        reference = baseline[f"{series}_mean"]
        mean = github[f"{series}_mean"] / reference
        axis.axhspan(mean.min(), mean.max(), color=color, alpha=0.13, linewidth=0, zorder=0)
        axis.axhline(1, color=MUTED, linewidth=1.2, linestyle=(0, (5, 3)), zorder=1)
        # Label the line at the end where the nearest point is furthest away
        distance = (mean - 1).abs()
        right = distance.iloc[-1] > distance.iloc[0]
        axis.annotate(
            f"Local baseline = {reference:.1f}{unit}",
            xy=(1 if right else 0, 1),
            xycoords=("axes fraction", "data"),
            xytext=(-4 if right else 4, 4),
            textcoords="offset points",
            ha="right" if right else "left",
            va="bottom",
            color=MUTED,
        )
        axis.errorbar(
            x,
            mean,
            yerr=mean * github[f"{series}_cv_pct"] / 100,
            fmt="o",
            color=color,
            markersize=6,
            elinewidth=1.5,
            capsize=4,
            capthick=1.5,
            zorder=3,
        )
        axis.set_title(title, loc="left", fontsize=10)
        spread = mean.max() / mean.min()
        axis.set_title(f"Highest / lowest mean: {spread:.2f}", loc="right", fontsize=9)
        axis.set_ylim(*y_range)
        axis.yaxis.set_major_locator(MultipleLocator(0.1))
        axis.set_xlim(-0.5, len(github) - 0.5)
        axis.grid(axis="y", color=GRID, linewidth=0.6)
        axis.set_axisbelow(True)
        axis.spines[["top", "right"]].set_visible(False)
        axis.spines[["left", "bottom"]].set_color("#c3c2b7")
        axis.tick_params(length=0)
    # "AMD EPYC 7763" -> two lines
    labels = [" ".join(c.split()[:2]) + "\n" + " ".join(c.split()[2:]) for c in github["cpu"]]
    figure.supylabel("Relative to the local baseline", fontsize=9)
    axes[-1].set_xticks(list(x), labels)
    return figure


def write_figure(runs, target: str, name: str, y_range=Y_RANGE) -> None:
    """Draw the figure for one target and write it to figures/<name>.pdf."""
    normalized = combine(normalize(runs, target, ANCHORS), list(ANCHORS))
    print(f"normalize: {len(normalized)} runs with the target and all anchors")

    summary = summarize_normalized(normalized, SERIES)
    is_baseline = summary["cpu"].str.startswith("Local baseline")
    github = summary[~is_baseline].sort_values(f"{SORT_BY}_mean", ascending=False)
    baseline = summary[is_baseline].iloc[0]
    columns = ["cpu", "runs", *(f"{p}_{s}" for p in PANELS for s in ("mean", "cv_pct"))]
    print(github[columns].round(2).to_string(index=False))
    print(baseline[columns].to_string())

    FIGURES.mkdir(exist_ok=True)
    path = FIGURES / f"{name}.pdf"
    draw(github, baseline, y_range).savefig(path)
    print(f"wrote {path}")


def main() -> None:
    args = parse_args(__doc__)

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load:      {len(runs)} rows")
    if args.trim:
        runs = trim_rounds(runs, args.trim)
        print(f"trim:      {len(runs)} rows, {args.trim:.0%} of the rounds off each end")

    name = "normalized_by_cpu" + (f"_trim{100 * args.trim:g}" if args.trim else "")
    write_figure(runs, TARGET, name)


if __name__ == "__main__":
    main()
