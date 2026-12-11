# setup an external venv
python3 -m venv dune-env
. dune-env/bin/activate
# psycopg2-binary: dunetests.yml runs ingest_benchmarks.py from this venv
pip install matplotlib mpi4py scipy numpy "pytest>=9.1.1,<9.2.0" pytest-benchmark psycopg2-binary

# now add dune-fem and dune-fem-dg to the toolchain
cd ../repos
dune-common/bin/dunecontrol --module=dune.fem.dg all
cd -
cd ../testing

# Benchmark the DG solve together with the anchors, on the same machine in
# the same job, so target/anchor normalization works as for the Python
# solver track. JSON goes to the repo root for upload + ingestion.
BENCHMARK_JSON="${BENCHMARK_JSON:-$PWD/../benchmark-dune.json}"

# CPU steal time during the benchmark run (Linux only), same method as
# testall.yml - exported to later steps via $GITHUB_ENV for ingestion.
if [ -r /proc/stat ]; then
  read -r _ u1 n1 s1 i1 w1 irq1 sirq1 st1 _ < /proc/stat
fi

python3 -m pytest test_dune_dg.py ../test_anchors.py \
  --benchmark-only \
  --benchmark-json="$BENCHMARK_JSON"

if [ -r /proc/stat ]; then
  read -r _ u2 n2 s2 i2 w2 irq2 sirq2 st2 _ < /proc/stat
  total_delta=$(( (u2+n2+s2+i2+w2+irq2+sirq2+st2) - (u1+n1+s1+i1+w1+irq1+sirq1+st1) ))
  if [ "$total_delta" -gt 0 ]; then
    steal_pct=$(awk -v s="$((st2 - st1))" -v t="$total_delta" 'BEGIN { printf "%.4f", (s/t)*100 }')
  else
    steal_pct="0"
  fi
  echo "Steal time during benchmark run: ${steal_pct}%"
  if [ -n "$GITHUB_ENV" ]; then
    echo "STEAL_PCT=$steal_pct" >> "$GITHUB_ENV"
  fi
fi
