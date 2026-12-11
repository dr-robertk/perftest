"""pytest-benchmark wrapper around the DUNE-FEM-DG Euler (Sod) solve.

Same problem and parameters as testdg.py, but timed through pytest-benchmark
so the result lands in the same JSON -> Supabase pipeline as the Python
solver and the anchors (see completeSourceInEnv.sh / dunetests.yml).

Only runs where the DUNE python bindings are importable (the dune-env venv
built in dunetests.yml); everywhere else (testall.yml, the local Docker
baseline) the whole module is skipped.
"""

import os

import pytest

# threading=False below, but keep the same environment as testdg.py
os.environ.setdefault("OMP_NUM_THREADS", "4")

pytest.importorskip("dune.femdg")

from dune.fem import parameter  # noqa: E402
from dune.femdg.testing import run  # noqa: E402

from euler import sod as problem  # noqa: E402

START_LEVEL = 4
POL_ORDER = 2
GRID = "alucube"
SPACE = "dgonb"
END_TIME = 0.1
# A single round is a full PDE solve (tens of seconds on CI), so keep the
# default low; override via env for local experiments.
ROUNDS = int(os.environ.get("DUNE_BENCH_ROUNDS", "5"))

PARAMETERS = {
    "fem.ode.odesolver": "EX",
    "fem.timeprovider.factor": 0.25,
    "fem.ode.order": 3,
    "femdg.limiter.admissiblefunctions": 1,
    "femdg.limiter.tolerance": 1,
    "femdg.limiter.epsilon": 1e-8,
}


def _primitive(Model, uh):
    return {"pressure": Model.toPrim(uh)[2]}


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    # run() writes VTK files into the cwd - keep them out of the repo (which
    # is bind-mounted from the host in the local-baseline container).
    old_cwd = os.getcwd()
    os.chdir(tmp_path_factory.mktemp("dune_dg_vtk"))
    try:
        parameter.append({"fem.verboserank": -1})
        Model = problem()
        Model.exact = None
        # Short solve first so all JIT compilation of the C++ modules
        # happens here, outside any timed round.
        _solve(Model, end_time=0.01)
        yield Model
    finally:
        os.chdir(old_cwd)


def _solve(Model, end_time):
    Model.endTime = end_time
    _, counters = run(
        Model,
        startLevel=START_LEVEL,
        polOrder=POL_ORDER,
        limiter="default",
        primitive=_primitive,
        saveStep=1e10,
        subsamp=2,
        dt=None,
        threading=False,
        grid=GRID,
        space=SPACE,
        parameters=PARAMETERS,
    )
    # [error, time-loop seconds, number of time steps, operator counters]
    return counters


def test_dune_dg_euler_sod(benchmark, model):
    loop_times = []
    timesteps = []

    def target():
        counters = _solve(model, END_TIME)
        loop_times.append(counters[1])
        timesteps.append(counters[2])
        return counters

    counters = benchmark.pedantic(target, iterations=1, rounds=ROUNDS)

    # pytest-benchmark times the whole run() call (grid + space setup, the
    # time loop, VTK output); run() also reports the time loop alone, so
    # keep that per round too - it is the purer solver measurement.
    benchmark.extra_info.update(
        {
            "problem": "sod",
            "dim": 2,
            "start_level": START_LEVEL,
            "pol_order": POL_ORDER,
            "grid": GRID,
            "space": SPACE,
            "end_time": END_TIME,
            "threading": False,
            "timesteps": timesteps[-1],
            "time_loop_seconds": loop_times,
        }
    )

    # Adaptive dt is deterministic for a fixed setup, so every round must do
    # identical work - otherwise the timings are not comparable.
    assert len(set(timesteps)) == 1, f"time-step count varied: {timesteps}"
    assert counters[2] > 0
