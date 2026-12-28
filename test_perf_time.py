import time

import pytest

from config import N
from singleThread import solveDirichletNeumann


def test_process_data(benchmark):
    benchmark.extra_info["n"] = N
    result = benchmark.pedantic(solveDirichletNeumann, iterations=2, rounds=20)

    assert len(result) == 3


def test_process_data_large(benchmark):
    n = 301
    benchmark.extra_info["n"] = n
    result = benchmark.pedantic(
        lambda: solveDirichletNeumann(n=n), iterations=1, rounds=10
    )

    assert len(result) == 3


@pytest.mark.benchmark(disable_gc=True)
def test_process_data_large_gc_disabled(benchmark):
    # Same solver, same grid size, same rounds/iterations as
    # test_process_data_large - the only difference is GC disabled during
    # timed rounds. Kept as a separate test, not a modification of the
    # original, so the two can be compared directly: does disabling GC
    # measurably tighten the within-model noise we've been trying to
    # explain via steal time and (eventually) CPU frequency?
    n = 301
    benchmark.extra_info["n"] = n
    result = benchmark.pedantic(
        lambda: solveDirichletNeumann(n=n), iterations=1, rounds=10
    )

    assert len(result) == 3


def test_process_data_extra_large(benchmark):
    n = 401
    benchmark.extra_info["n"] = n
    result = benchmark.pedantic(
        lambda: solveDirichletNeumann(n=n), iterations=1, rounds=10
    )

    assert len(result) == 3


def test_process_data_large_parts(benchmark, monkeypatch):
    # Where the n=301 solver spends its time, for choosing anchors that resemble
    # it. The timers wrap the functions from here, so the solver's code is
    # unchanged. Each is called only 30 times per solve, but use
    # test_process_data_large, not this test, for the solver's runtime. Kept
    # last here so that the solver tests above run under the same conditions as
    # before; the run_last anchors come after it.
    import room  # not at the top: config must be imported before room

    n = 301
    rounds = 3
    seconds = {"solve": 0.0, "build": 0.0}

    def timed(part, function):
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                seconds[part] += time.perf_counter() - start

        return wrapper

    # solve: SuperLU. build: assembling the sparse matrix.
    monkeypatch.setattr(room.linalg, "spsolve", timed("solve", room.linalg.spsolve))
    monkeypatch.setattr(room.Room, "_getSystem", timed("build", room.Room._getSystem))

    benchmark.extra_info["n"] = n
    result = benchmark.pedantic(
        lambda: solveDirichletNeumann(n=n), iterations=1, rounds=rounds
    )
    # Mean per solve, comparable to the test's mean_seconds
    for part, total in seconds.items():
        benchmark.extra_info[f"{part}_seconds"] = total / rounds

    assert len(result) == 3
    assert all(total > 0 for total in seconds.values())
