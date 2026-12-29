#!/usr/bin/env python3
"""Where the original memcopy anchor spends its time.

Usage:
    python analysis/memcopy_profile.py

Unlike the other scripts here, this measures on the computer it runs on instead
of using the database. Run it on an idle computer with 3 GB of free memory. It
takes about a minute.

The anchor itself is not changed. Its two steps are repeated on arrays of the
same size, both with new memory, as in the anchor, and with memory that is
reused:

    random numbers     the two rng.random calls, reusing memory
    triad              b + 3 * c, reusing memory (what the optimized anchor does)
    new memory         the extra time of both steps with new memory. Four arrays
                       are allocated: b, c, 3 * c and the result.

The parts are measured independently of the whole anchor, so their sum is a
check. The measurements alternate over several cycles, so that a computer that
gets slower or faster affects all of them.
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent.parent))
from anchor_memcopy import memcopy_anchor  # noqa: E402

from latex import write_table  # noqa: E402

N = 80_000_000
CYCLES = 4
CALLS = 3  # per cycle


def random_new():
    rng = np.random.default_rng(seed=0)
    return rng.random(N), rng.random(N)


def random_reused(b, c):
    rng = np.random.default_rng(seed=0)
    rng.random(out=b)
    rng.random(out=c)


def triad_reused(b, c, result):
    np.multiply(c, 3.0, out=result)
    np.add(b, result, out=result)


def measure() -> pd.DataFrame:
    """Seconds per call, one column per measurement."""
    seconds: dict[str, list[float]] = {}

    def timed(name, function, *arrays):
        function(*arrays)  # not timed: the first call is slower
        for _ in range(CALLS):
            start = time.perf_counter()
            result = function(*arrays)
            seconds.setdefault(name, []).append(time.perf_counter() - start)
            del result

    for _ in range(CYCLES):
        # At most four arrays (2.6 GB) exist at the same time
        timed("whole", memcopy_anchor)
        timed("random_new", random_new)
        b, c = np.ones(N), np.ones(N)
        timed("random_reused", random_reused, b, c)
        timed("triad_new", lambda b, c: b + 3.0 * c, b, c)
        result = np.ones(N)
        timed("triad_reused", triad_reused, b, c, result)
        del b, c, result
    return pd.DataFrame(seconds)


def main() -> None:
    seconds = measure()
    print(seconds.describe().round(3).to_string())
    median = seconds.median()

    new_memory = (
        median["random_new"]
        - median["random_reused"]
        + median["triad_new"]
        - median["triad_reused"]
    )
    table = pd.DataFrame(
        [
            ("Random numbers", median["random_reused"]),
            ("New memory", new_memory),
            ("Triad", median["triad_reused"]),
        ],
        columns=["part", "seconds"],
    )
    total = table["seconds"].sum()
    print(f"\nsum of the parts {total:.3f} s, whole anchor {median['whole']:.3f} s")
    table.loc[len(table)] = ("Sum", total)
    table.loc[len(table)] = ("Whole anchor, measured directly", median["whole"])
    table["share"] = 100 * table["seconds"] / total
    print(table.round(3).to_string(index=False))

    path = write_table(
        table,
        {
            "part": ("Part", None),
            "seconds": ("Time (s)", "{:.2f}"),
            "share": (r"Share (\%)", "{:.0f}"),
        },
        "memcopy_profile",
        last_rows_apart=2,
    )
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
