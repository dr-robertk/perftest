import os

# set number of threads to be used for thread parallel version
os.environ['OMP_NUM_THREADS'] = '4'

from dune.fem import parameter
from dune.femdg.testing import run

# from euler import constant as problem
from euler import sod as problem
# from euler import vortex as problem
# from euler import leVeque as problem
# from euler import radialSod3 as problem

dim = 2
gamma = 1.4

parameter.append({"fem.verboserank": -1})
#parameter.append({"fem.threads.verbose": True})

primitive=lambda Model,uh: {"pressure": Model.toPrim(uh)[2]}
parameters = {"fem.ode.odesolver": "EX",
              "fem.timeprovider.factor": 0.25,
              "fem.ode.order": 3,
              "femdg.limiter.admissiblefunctions": 1,
              "femdg.limiter.tolerance": 1,
              "femdg.limiter.epsilon": 1e-8}
#-----------------
# "dgadvectionflux.method": "EULER-HLLC", "EULER-HLL", "LLF"
# default value is 'LLF'
#-----------------
# femdg.limiter.tolerance: 1 (tolerance for shock indicator)
# femdg.limiter.epsilon: 1e-8 (epsilon to avoid rounding errors)
# femdg.limiter.admissiblefunctions:
#    0 = only dg solution | 1 = only reconstruction | 2 = both
#-----------------

Model = problem()
Model.exact = None

def runDGTest(T = 0.25):
    Model.endTime = T
    solution, counters = run(Model,
            startLevel=4, polOrder=2, limiter="default",
            primitive=primitive, saveStep=1e10, subsamp=2,
            dt=None,threading=False,grid="alucube", space="dgonb",
            parameters=parameters)
    print(f"*** Run time = {counters[1]} sec ***")

ANCHOR_T = 0.01

# use shorter end time for testing and compilation
runDGTest(T=ANCHOR_T)

# timed runs: `pytest testdg.py --benchmark-json=...` (the warmup above
# runs once when pytest imports this file, outside the timing)


def test_anchor_dg_euler_sod(benchmark):
    # DUNE-side anchor: the same short T=0.01 run as the warmup above. The
    # warmup takes the one-off JIT compile, so these rounds time the
    # same code as test_dg_euler_sod, just over a shorter end time. It
    # lives here, not in test_anchors.py, because it needs DUNE, and
    # test_anchors.py also runs in testall.yml, which has no DUNE.
    benchmark.extra_info["T"] = ANCHOR_T
    benchmark.pedantic(runDGTest, args=(ANCHOR_T,), rounds=10)


def test_dg_euler_sod(benchmark):
    benchmark.pedantic(runDGTest, args=(0.1,), rounds=5)
