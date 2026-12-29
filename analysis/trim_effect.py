#!/usr/bin/env python3
"""How CV and spread change when each run's extreme rounds are removed.

Usage:
    python analysis/trim_effect.py              # 10% of the rounds off each end
    python analysis/trim_effect.py --trim 0.20

Every number is the value with trimmed rounds minus the value with all rounds, so
negative means less variation after trimming. CV changes are in percentage
points. No runs are removed (see trim_rounds in steps.py), so both sides describe
the same runs. The values themselves come from the other scripts.
"""

import pandas as pd

import anchor_normalization as anchors
import gc_comparison as gc
import memcopy_comparison as memcopy
import runtime_variation as runtime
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

DEFAULT_TRIM = 0.10


def change(before: pd.DataFrame, after: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """after - before for every other column, with rows matched on `keys`.

    Rows keep the order of `before`.
    """
    before = before.set_index(keys)
    after = after.set_index(keys)
    assert set(before.index) == set(after.index)
    return (after.loc[before.index] - before).reset_index()


def signed(value: float) -> str:
    """Two decimals with a sign, and no sign if it rounds to zero."""
    text = f"{abs(value):.2f}"
    if float(text) == 0:
        return text
    return ("$-$" if value < 0 else "+") + text


def by_grid_size(runs: pd.DataFrame) -> pd.DataFrame:
    summary = runtime.summarize(runtime.select_tests(runs))
    summary["ci_provider"] = summary["ci_provider"].map(runtime.ENVIRONMENTS)
    return summary[["ci_provider", "grid_n", "cv_pct", "spread"]]


def by_model(
    normalized: pd.DataFrame, series: list[str], statistics: list[str]
) -> pd.DataFrame:
    # The CPU models are sorted by "raw", the runtime. For GC that is "raw_on".
    normalized = normalized.assign(raw=normalized[series[0]])
    summary = summarize_normalized(normalized, list(dict.fromkeys(["raw", *series])))
    columns = [f"{name}_{statistic}" for name in series for statistic in statistics]
    return summary[["cpu", *columns]]


def main() -> None:
    args = parse_args(__doc__)
    fraction = args.trim or DEFAULT_TRIM

    runs = load_query("clean_benchmarks.sql", args.until)
    print(f"load: {len(runs)} rows")
    # (all rounds, trimmed rounds)
    both = (runs, trim_rounds(runs, fraction))

    def write(tables, keys, columns, name, **layout) -> None:
        difference = change(*tables, keys)
        print(f"\n{name}:")
        print(difference.round(3).to_string(index=False))
        values = [column for column in columns if column not in keys]
        difference[values] = difference[values].map(signed)
        path = write_table(difference, columns, name, fraction, **layout)
        print(f"wrote {path}")

    write(
        [by_grid_size(r) for r in both],
        ["ci_provider", "grid_n"],
        {
            "ci_provider": ("Environment", None),
            "grid_n": ("$n$", "{:.0f}"),
            "cv_pct": ("CV", None),
            "spread": ("Spread", None),
        },
        "change_runtime",
    )

    normalized = [
        combine(normalize(r, anchors.TARGET, anchors.ANCHORS), list(anchors.ANCHORS))
        for r in both
    ]
    columns = {"cpu": ("CPU model", None)}
    for name in anchors.SERIES:
        columns[f"{name}_cv_pct"] = ("CV", None)
        columns[f"{name}_spread"] = ("Spread", None)
    write(
        [by_model(n, anchors.SERIES, ["cv_pct", "spread"]) for n in normalized],
        ["cpu"],
        columns,
        "change_normalization",
        last_rows_apart=1,
        header_groups=[
            ("", 1),
            ("Runtime", 2),
            *((anchors.HEADINGS[name], 2) for name in anchors.SERIES[1:]),
        ],
    )
    write(
        [spread_across_models(n, anchors.SERIES) for n in normalized],
        ["measure"],
        {
            "measure": ("Spread", None),
            **{name: (anchors.SPREAD_COLUMNS[name][0], None) for name in anchors.SERIES},
        },
        "change_spread_across",
    )

    comparisons = {
        "memcopy": (
            [normalize(r, memcopy.TARGET, memcopy.ANCHORS) for r in both],
            memcopy.SERIES,
            memcopy.HEADINGS,
            [("", 3), memcopy.OPTIMIZED_GROUP],
        ),
        "gc": (
            [gc.normalize_both(r) for r in both],
            gc.SERIES,
            {name: name.rsplit("_", 1)[1].capitalize() for name in gc.SERIES},
            [("", 1), *gc.GC_GROUPS],
        ),
    }
    for name, (normalized, series, headings, header_groups) in comparisons.items():
        write(
            [by_model(n, series, ["cv_pct"]) for n in normalized],
            ["cpu"],
            {
                "cpu": ("CPU model", None),
                **{f"{column}_cv_pct": (headings[column], None) for column in series},
            },
            f"change_{name}_cv",
            last_rows_apart=1,
            header_groups=header_groups,
        )
        write(
            [spread_across_models(n, series) for n in normalized],
            ["measure"],
            {
                "measure": ("Spread", None),
                **{column: (headings[column], None) for column in series},
            },
            f"change_{name}_spread",
            header_groups=header_groups,
        )


if __name__ == "__main__":
    main()
