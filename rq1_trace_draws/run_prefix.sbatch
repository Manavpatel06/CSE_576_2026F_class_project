#!/bin/bash
# Reasoning-prefix experiment on Qwen3-14B: score the next tool after the first 25/50/75/100% of each
# already-sampled trace (traces.jsonl, truncated traces skipped). No new traces are generated.
# 221 traces x 4 = 884 scoring calls; resumable: if it hits the time limit, resubmit.
# Submit from your home directory (the folder containing rq1_trace_draws/):
#   mkdir -p rq1_trace_draws/logs && sbatch --export=ALL,ENVNAME=genai25.09 rq1_trace_draws/run_prefix.sbatch
#SBATCH -J rq1_prefix
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -N 1
#SBATCH --gres=gpu:a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-2
#SBATCH -o rq1_trace_draws/logs/prefix.%j.out
#SBATCH -e rq1_trace_draws/logs/prefix.%j.err
#SBATCH --mail-type=END,FAIL

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODEL=${MODEL:-Qwen/Qwen3-14B}
ENVNAME=${ENVNAME:-genai25.09}
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

echo "== $(date) on $(hostname): model=$MODEL env=$ENVNAME"
nvidia-smi --query-gpu=name,memory.total --format=csv

MODEL_DIR="$HF_HOME/hub/models--$(echo "$MODEL" | sed 's#/#--#')"
[ -d "$MODEL_DIR" ] || { echo "ERROR: no cached weights at $MODEL_DIR"; exit 1; }

module load mamba/latest
source activate "$ENVNAME" || true
PY=/packages/envs/$ENVNAME/bin/python
[ -x "$PY" ] || PY=$(command -v python)
echo "python in use: $PY"

cd rq1_trace_draws
echo "== plan"
"$PY" prefix_traces.py --dry-run --model "$MODEL"
echo "== score prefixes"
"$PY" prefix_traces.py --model "$MODEL"
echo "== analyze"
"$PY" analyze_prefix.py
echo "== done $(date)"
