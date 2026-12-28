import resource

import numpy as np
import pytest

from anchor_components import (
    ALLOC_ARRAYS,
    ALLOC_N,
    RNG_FILLS,
    RNG_N,
    SPARSE_M,
    alloc_anchor,
    assembly_anchor,
    prepare,
    release,
    rng_anchor,
    sparse_anchor,
)
from anchor_matmul import matmul_anchor
from anchor_memcopy import memcopy_anchor
from anchor_memcopy_optimized import N as MEMCOPY_OPTIMIZED_N
from anchor_memcopy_optimized import memcopy_anchor_optimized
from threadpoolctl import threadpool_limits


@pytest.fixture(autouse=True)
def record_page_faults(benchmark):
    # Page faults and kernel time over the whole test, read outside the timed
    # rounds. In one CI job (run_id 731) the memcopy anchor was 2.4x slower
    # than normal, probably because of slow page faults; this can confirm it
    # if it happens again. Stored in extra_info_json.
    before = resource.getrusage(resource.RUSAGE_SELF)
    yield
    after = resource.getrusage(resource.RUSAGE_SELF)
    benchmark.extra_info["minor_faults"] = after.ru_minflt - before.ru_minflt
    benchmark.extra_info["kernel_seconds"] = round(after.ru_stime - before.ru_stime, 4)


def test_anchor_matmul(benchmark):
    n = 5120
    benchmark.extra_info["n"] = n
    result = benchmark.pedantic(lambda: matmul_anchor(n=n), iterations=1, rounds=10)

    assert result.shape == (n, n)


def test_anchor_matmul_1thread(benchmark):
    # Same anchor as test_anchor_matmul, but with BLAS limited to one thread.
    # By default OpenBLAS uses every core (platform_diagnostics shows a
    # CPU/wall ratio of ~4 on the 4-vCPU runners and the local i5), while
    # the targets it normalizes (room solver, DUNE DG with threading=False)
    # are single-threaded. The limit wraps the whole pedantic call so it
    # adds nothing to the timed rounds.
    n = 5120
    benchmark.extra_info["n"] = n
    benchmark.extra_info["blas_threads"] = 1
    with threadpool_limits(limits=1, user_api="blas"):
        result = benchmark.pedantic(lambda: matmul_anchor(n=n), iterations=1, rounds=10)

    assert result.shape == (n, n)


def test_anchor_memcopy(benchmark):
    n = 80_000_000
    benchmark.extra_info["n"] = n
    result = benchmark.pedantic(lambda: memcopy_anchor(n=n), iterations=1, rounds=10)

    assert result.shape == (n,)


def test_anchor_memcopy_optimized(benchmark):
    # Unlike the other anchors, a single call here is only ~55-190ms (no
    # allocation overhead left to pad it out), short enough that fixed
    # per-call costs (timer resolution, dispatch overhead) may dominate the
    # measurement proportionally. iterations=10 batches 10 calls per timed
    # sample (pytest-benchmark divides the batch time by 10 for the
    # reported per-call mean), bringing the measured duration back to
    # ~0.5-1.9s - the same order of magnitude as the other anchors - without
    # reintroducing any allocation.
    benchmark.extra_info["n"] = MEMCOPY_OPTIMIZED_N
    result = benchmark.pedantic(memcopy_anchor_optimized, iterations=10, rounds=10)

    assert result.shape == (MEMCOPY_OPTIMIZED_N,)


def test_anchor_memcopy_optimized_iter30(benchmark):
    # Same anchor as test_anchor_memcopy_optimized, batched 30 calls per
    # timed sample instead of 10 - a separate test name (and thus its own
    # rows, distinguished further by the recorded `iterations` value) so we
    # can compare noise across batch sizes on real CI without losing the
    # iterations=10 data already collected.
    benchmark.extra_info["n"] = MEMCOPY_OPTIMIZED_N
    result = benchmark.pedantic(memcopy_anchor_optimized, iterations=30, rounds=10)

    assert result.shape == (MEMCOPY_OPTIMIZED_N,)


def test_anchor_memcopy_optimized_iter100(benchmark):
    # Same anchor again, batched 100 calls per timed sample - testing
    # whether noise keeps dropping with more iterations or has already
    # flattened out by iterations=30.
    benchmark.extra_info["n"] = MEMCOPY_OPTIMIZED_N
    result = benchmark.pedantic(memcopy_anchor_optimized, iterations=100, rounds=10)

    assert result.shape == (MEMCOPY_OPTIMIZED_N,)


# The four anchors below each isolate one type of work (anchor_components.py).
# run_last (conftest.py) moves them after every other benchmark in the session,
# including the solver and DG tests, so that they can't affect those.


@pytest.fixture
def component_inputs():
    prepare()
    yield
    release()


@pytest.mark.run_last
def test_anchor_rng(benchmark, component_inputs):
    benchmark.extra_info["n"] = RNG_N
    benchmark.extra_info["fills"] = RNG_FILLS
    result = benchmark.pedantic(rng_anchor, iterations=1, rounds=10)

    assert result.shape == (RNG_N,)


@pytest.mark.run_last
def test_anchor_alloc(benchmark):
    benchmark.extra_info["n"] = ALLOC_N
    benchmark.extra_info["arrays"] = ALLOC_ARRAYS
    pages = benchmark.pedantic(alloc_anchor, iterations=1, rounds=10)

    assert pages == ALLOC_ARRAYS * ALLOC_N // 512


@pytest.mark.run_last
def test_anchor_sparse(benchmark, component_inputs):
    benchmark.extra_info["n"] = SPARSE_M
    result = benchmark.pedantic(sparse_anchor, iterations=1, rounds=10)

    assert result.shape == (SPARSE_M**2,)
    assert np.all(result > 0)


@pytest.mark.run_last
def test_anchor_assembly(benchmark):
    benchmark.extra_info["n"] = SPARSE_M
    result = benchmark.pedantic(assembly_anchor, iterations=1, rounds=10)

    assert result.shape == (SPARSE_M**2, SPARSE_M**2)
    assert result[1, 1] == 3.0
