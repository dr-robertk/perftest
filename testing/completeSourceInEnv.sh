# setup an external venv
python3 -m venv dune-env
. dune-env/bin/activate
pip install matplotlib mpi4py scipy numpy "pytest>=9.1.1,<9.2.0" pytest-benchmark psycopg2-binary threadpoolctl

# now add dune-fem and dune-fem-dg to the toolchain
cd ../repos
dune-common/bin/dunecontrol --module=dune.fem.dg all
cd -
cd ../testing

# start dg test
# anchors must come first: pytest changing sys.path after dune is imported
# breaks DUNE's JIT module loading ("No module named 'dune.generated'")
python3 -m pytest ../test_anchors.py testdg.py --benchmark-json=../benchmark-dune.json
