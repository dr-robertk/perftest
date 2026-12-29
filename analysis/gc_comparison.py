#!/usr/bin/env python3
"""The n=301 solver with Python's garbage collector on and off, normalized.

Usage:
    python analysis/gc_comparison.py              # all timed rounds
    python analysis/gc_comparison.py --trim 0.10  # drop 10% of each run's rounds at each end

--trim is applied to the rounds of every test, anchors included, before
normalizing. It never removes a run.

Both versions of the test run in the same CI job, so they are divided by the
same anchor measurements. Only the solver's garbage collector is turned off,
not the anchors'. A lower CV or spread with GC off means that the garbage
collector adds variation that the anchors don't remove.

Only runs with both tests are used (since 18 Nov), so the GC-on numbers differ
from those in anchor_normalization.py. The GC-off test always runs right after
the GC-on test, so an effect of the order can't be told apart from GC.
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

TARGETS = {
    "on": "test_process_data_large",  # n=301
    "off": "test_process_data_large_gc_disabled",
}
ANCHORS = {
    "matmul": "test_anchor_matmul",
    "memcopy": "test_anchor_memcopy",
}

HEADINGS = {
    "raw": "Runtime",
    "matmul": r"$/$ matmul",
    "memcopy": r"$/$ memcopy",
    "combined": r"Geom.\ mean",
}
# On and off next to each other: raw_on, raw_off, matmul_on, ...
SERIES = [f"{name}_{gc}" for name in HEADINGS for gc in TARGETS]
GC_GROUPS = [(heading, len(TARGETS)) for heading in HEADINGS.values()]


def _columns(suffix: str, number_format: str) -> dict:
    return {
        f"{name}_{gc}{suffix}": (gc.capitalize(), number_format)
        for name in HEADINGS
        for gc in TARGETS
    }


CV_COLUMNS = {
    "cpu": ("CPU model", None),
    "runs": ("Runs", "{:d}"),
    **_columns("_cv_pct", "{:.1f}"),
}
SPREAD_COLUMNS = {"measure": ("Spread", None), **_columns("", "{:.2f}")}


def normalize_both(runs):
    """One row per run that has both tests and all anchors, with SERIES as columns."""
    keys = ["run_id", "ci_provider", "cpu_brand"]
    on, off = (
        combine(normalize(runs, target, ANCHORS), list(ANCHORS))
        for target in TARGETS.values()
    )
    return on.merge(off, on=keys, suffixes=("_on", "_off"), validate="one_to_one")


def main() -> None:
    args = parse_args(__doc__)

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load:      {len(runs)} rows")

    if args.trim:
        runs = trim_rounds(runs, args.trim)
        print(f"trim:      {len(runs)} rows, {args.trim:.0%} of the rounds off each end")

    normalized = normalize_both(runs)
    print(f"normalize: {len(normalized)} runs with both tests and all anchors")

    # label_cpus sorts by "raw_mean": use the runtime with GC on
    summary = summarize_normalized(
        normalized.assign(raw=normalized["raw_on"]), ["raw", *SERIES]
    )
    cv = summary[["cpu", "runs", *(f"{name}_cv_pct" for name in SERIES)]]
    print("\nCV (%):")
    print(cv.round(2).to_string(index=False))

    ratio = normalized["raw_off"] / normalized["raw_on"]
    print("\nRuntime with GC off / on, per run:")
    print(ratio.groupby(normalized["ci_provider"]).describe().round(3).to_string())

    across = spread_across_models(normalized, SERIES)
    print("\nSpread across all GitHub CPU models:")
    print(across.round(3).to_string(index=False))

    path = write_table(
        cv,
        CV_COLUMNS,
        "gc_cv",
        args.trim,
        last_rows_apart=1,
        header_groups=[("", 2), *GC_GROUPS],
    )
    print(f"\nwrote {path}")
    path = write_table(
        across, SPREAD_COLUMNS, "gc_spread", args.trim, header_groups=[("", 1), *GC_GROUPS]
    )
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
