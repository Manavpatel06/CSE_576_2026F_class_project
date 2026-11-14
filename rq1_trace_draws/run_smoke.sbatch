#!/bin/bash
# Smoke test for the trace-draw sampler: 2 points x 2 draws = 4 traces, Qwen3-14B, 1 A100.
# Modeled on Prem's rq4/run_rq4.sbatch (same partition, QOS, account, GPU, offline HF cache).
# Submit from the repo root:
#   mkdir -p rq1_trace_draws/logs && sbatch rq1_trace_draws/run_smoke.sbatch
# Options: sbatch --export=ALL,ENVNAME=rq1,MODEL=Qwen/Qwen3-14B rq1_trace_draws/run_smoke.sbatch
#SBATCH -J rq1_smoke
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-1
#SBATCH -o rq1_trace_draws/logs/smoke.%j.out
#SBATCH -e rq1_trace_draws/logs/smoke.%j.err
#SBATCH --mail-type=END,FAIL

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODEL=${MODEL:-Qwen/Qwen3-14B}
ENVNAME=${ENVNAME:-rq4}
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_OFFLINE=1          # weights must already be in $HF_HOME; never hit the network mid-job
export PYTHONUNBUFFERED=1

echo "== $(date) on $(hostname): model=$MODEL env=$ENVNAME HF_HOME=$HF_HOME"
nvidia-smi --query-gpu=name,memory.total --format=csv

# Fail fast with a clear message if the weights are not cached.
MODEL_DIR="$HF_HOME/hub/models--$(echo "$MODEL" | sed 's#/#--#')"
if [ ! -d "$MODEL_DIR" ]; then
  echo "ERROR: no cached weights at $MODEL_DIR (download them on a login node first)"; exit 1
fi

module load mamba/latest
source activate "$ENVNAME" || true
# Use the environment's own interpreter by absolute path, so a stale PATH inherited from the
# submitting shell (e.g. another active env) cannot pick the wrong python.
PY=/packages/envs/$ENVNAME/bin/python
[ -x "$PY" ] || PY=$(command -v python)
echo "python in use: $PY"
"$PY" -c "import sys, torch, transformers, accelerate; print('python', sys.version.split()[0], 'torch', torch.__version__, 'transformers', transformers.__version__, 'accelerate', accelerate.__version__, 'cuda', torch.cuda.is_available())"

cd rq1_trace_draws
echo "== unit tests on the cluster python"
"$PY" -m unittest test_sample_traces 2>&1 | tail -4

echo "== smoke test: 2 points x 2 draws"
"$PY" sample_traces.py --limit-points 2 --n 2 --out smoke.jsonl --model "$MODEL"

echo "== summary"
"$PY" - <<'PY'
import json
recs = [json.loads(l) for l in open("smoke.jsonl") if l.strip()]
print(len(recs), "traces written")
for r in recs:
    print(r["id"], "draw", r["draw"], "tokens", r["n_tokens"], "truncated", r["truncated"],
          "seconds", r["gen_seconds"], "| starts:", r["trace"][:70].replace("\n", " "))
PY
echo "== done $(date)"
