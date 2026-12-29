#!/usr/bin/env python3
"""The original memcopy anchor against the optimized one, for the n=301 solver.

Usage:
    python analysis/memcopy_comparison.py              # all timed rounds
    python analysis/memcopy_comparison.py --trim 0.10  # drop 10% of each run's rounds at each end

--trim is applied to the rounds of every test, anchors included, before
normalizing. It never removes a run.

The original allocates new memory on every call; the optimized one reuses its
buffers and is timed in batches of 10, 30 or 100 calls. The solver's runtime is
divided by each of them, as in anchor_normalization.py. A lower CV or spread
means that the anchor removes more of the variation.

Only runs with all four anchors are used (since 18 Nov), so the numbers for the
original memcopy differ from those in anchor_normalization.py.
"""

from data import load_query
from latex import write_table
from steps import (
    normalize,
    parse_args,
    spread_across_models,
    spread_within_models,
    summarize_normalized,
    trim_rounds,
)

TARGET = "test_process_data_large"  # n=301

ANCHORS = {
    "memcopy": "test_anchor_memcopy",
    "opt10": "test_anchor_memcopy_optimized",
    "opt30": "test_anchor_memcopy_optimized_iter30",
    "opt100": "test_anchor_memcopy_optimized_iter100",
}

SERIES = ["raw", *ANCHORS]
HEADINGS = {
    "raw": "Runtime",
    "memcopy": "Original",
    "opt10": "10",
    "opt30": "30",
    "opt100": "100",
}

CV_COLUMNS = {
    "cpu": ("CPU model", None),
    "runs": ("Runs", "{:d}"),
    **{f"{name}_cv_pct": (HEADINGS[name], "{:.1f}") for name in SERIES},
}
SPREAD_COLUMNS = {
    "measure": ("Spread", None),
    **{name: (HEADINGS[name], "{:.2f}") for name in SERIES},
}
# Above the last three columns of both tables
OPTIMIZED_GROUP = ("Optimized, iterations", 3)


def main() -> None:
    args = parse_args(__doc__)

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load:      {len(runs)} rows")

    if args.trim:
        runs = trim_rounds(runs, args.trim)
        print(f"trim:      {len(runs)} rows, {args.trim:.0%} of the rounds off each end")

    normalized = normalize(runs, TARGET, ANCHORS)
    print(f"normalize: {len(normalized)} runs with the target and all anchors")

    summary = summarize_normalized(normalized, SERIES)
    cv = summary[["cpu", "runs", *(f"{name}_cv_pct" for name in SERIES)]]
    print("\nCV (%):")
    print(cv.round(2).to_string(index=False))
    print("\nMean:")
    print(summary[["cpu", *(f"{name}_mean" for name in SERIES)]].round(2).to_string(index=False))

    print("\nSpread (highest / lowest) within each GitHub CPU model:")
    print(spread_within_models(normalized, SERIES).round(3).to_string(index=False))

    across = spread_across_models(normalized, SERIES)
    print("\nSpread across all GitHub CPU models:")
    print(across.round(3).to_string(index=False))

    path = write_table(
        cv,
        CV_COLUMNS,
        "memcopy_cv",
        args.trim,
        last_rows_apart=1,
        header_groups=[("", 4), OPTIMIZED_GROUP],
    )
    print(f"\nwrote {path}")
    path = write_table(
        across,
        SPREAD_COLUMNS,
        "memcopy_spread",
        args.trim,
        header_groups=[("", 3), OPTIMIZED_GROUP],
    )
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
