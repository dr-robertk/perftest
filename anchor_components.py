"""Anchors that each isolate one type of work, to test why anchors differ.

The original memcopy anchor normalizes the room solver better than the
optimized one, although the optimized one is less noisy. The difference
between them is random number generation and memory allocation, so those are
split into rng_anchor and alloc_anchor. The other two do the kinds of work that
the solver itself consists of: sparse_anchor solves a sparse system (SuperLU,
about 80% of the solver's time) and assembly_anchor builds a sparse matrix
(most of the rest).

Hypothesis (see the decision log): an anchor removes hardware differences
better the more its mix of work resembles the target's.

Neither shares code with the solver (room.py), so a regression there still
shows in target/anchor. A regression in SciPy itself would cancel out, though.

Importing this module allocates nothing large: the inputs are created on first
use, by prepare(), so that they can't affect benchmarks that run earlier.
"""

from functools import cache

import numpy as np
from scipy.sparse import diags_array, eye_array, kron
from scipy.sparse.linalg import spsolve

PAGE_DOUBLES = 4096 // 8

# 160M numbers per call, as in anchor_memcopy, but written to a reused 128 MB
# buffer.
RNG_N = 16_000_000
RNG_FILLS = 10

# Same array size as anchor_memcopy, which has three such arrays per call.
ALLOC_N = 80_000_000
ALLOC_ARRAYS = 3

# Unknowns = SPARSE_M**2, for both the sparse and the assembly anchor
SPARSE_M = 250


@cache
def _rng_buffer() -> np.ndarray:
    buffer = np.empty(RNG_N)
    buffer.fill(0.0)  # fault in its pages now, not in the first timed call
    return buffer


@cache
def _sparse_system(m: int = SPARSE_M):
    """2D five-point Laplacian on an m x m grid, with a fixed right-hand side."""
    line = diags_array([-1.0, 2.0, -1.0], offsets=[-1, 0, 1], shape=(m, m))
    identity = eye_array(m)
    matrix = (kron(identity, line) + kron(line, identity)).tocsc()
    return matrix, np.random.default_rng(seed=0).random(m * m)


def prepare() -> None:
    """Create the inputs. Call before timing, so it isn't part of round one."""
    _rng_buffer()
    _sparse_system()


def release() -> None:
    """Free the inputs again."""
    _rng_buffer.cache_clear()
    _sparse_system.cache_clear()


def rng_anchor() -> np.ndarray:
    """Random number generation, without allocating memory."""
    buffer = _rng_buffer()
    rng = np.random.default_rng(seed=0)
    for _ in range(RNG_FILLS):
        rng.random(out=buffer)
    return buffer


def alloc_anchor() -> int:
    """Memory allocation: get new pages from the OS and touch each one once.

    The arrays are freed one at a time to keep the peak memory use low.
    """
    pages = 0
    for _ in range(ALLOC_ARRAYS):
        array = np.empty(ALLOC_N)
        array[::PAGE_DOUBLES] = 1.0
        pages += len(array[::PAGE_DOUBLES])
        del array
    return pages


def sparse_anchor() -> np.ndarray:
    """Direct solve (SuperLU) of a small, fixed sparse system."""
    matrix, rhs = _sparse_system()
    return spsolve(matrix, rhs)


def assembly_anchor(m: int = SPARSE_M):
    """Build a sparse matrix, edit entries along one side, convert it to CSR.

    Most of the time goes to the LIL format, which stores every row as Python
    lists: many small objects rather than number crunching.
    """
    size = m * m
    matrix = diags_array(
        [-1.0, -1.0, 4.0, -1.0, -1.0],
        offsets=[-m, -1, 0, 1, m],
        shape=(size, size),
        format="lil",
    )
    for row in range(1, m - 1):
        matrix[row, row] = 3.0
        matrix[row, row - 1] = -1.0
        matrix[row, row + 1] = -1.0
        matrix[row, row + m] = -1.0
    return matrix.tocsr()
