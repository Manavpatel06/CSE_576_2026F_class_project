#!/bin/bash
# Main trace-draw run: validate scorer -> sample N traces per point -> score them. Qwen3-14B, 1 A100.
# Everything is resumable: if the job hits the time limit, resubmit and it continues where it stopped.
# Submit from your home directory (the folder containing rq1_trace_draws/):
#   mkdir -p rq1_trace_draws/logs && sbatch --export=ALL,ENVNAME=genai25.09 rq1_trace_draws/run_main.sbatch
# Options: --export=ALL,ENVNAME=genai25.09,N=8,TIERS="A1 A2 B C"
#SBATCH -J rq1_main
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-2
#SBATCH -o rq1_trace_draws/logs/main.%j.out
#SBATCH -e rq1_trace_draws/logs/main.%j.err
#SBATCH --mail-type=END,FAIL

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODEL=${MODEL:-Qwen/Qwen3-14B}
ENVNAME=${ENVNAME:-genai25.09}
N=${N:-8}
TIERS=${TIERS:-"A1 A2 B C"}
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1

echo "== $(date) on $(hostname): model=$MODEL env=$ENVNAME N=$N tiers=$TIERS"
nvidia-smi --query-gpu=name,memory.total --format=csv

MODEL_DIR="$HF_HOME/hub/models--$(echo "$MODEL" | sed 's#/#--#')"
[ -d "$MODEL_DIR" ] || { echo "ERROR: no cached weights at $MODEL_DIR"; exit 1; }

module load mamba/latest
source activate "$ENVNAME" || true
PY=/packages/envs/$ENVNAME/bin/python
[ -x "$PY" ] || PY=$(command -v python)
echo "python in use: $PY"
"$PY" -c "import sys, torch, transformers, accelerate; print('python', sys.version.split()[0], 'torch', torch.__version__, 'transformers', transformers.__version__, 'accelerate', accelerate.__version__, 'cuda', torch.cuda.is_available())"

cd rq1_trace_draws

echo "== 1/3 validate scorer against Prem's rq4_scores.csv"
VAL=0
"$PY" score_traces.py --validate --model "$MODEL" || VAL=$?
echo "validation exit code: $VAL (0 = passed)"

echo "== 2/3 sample $N traces per point, tiers: $TIERS"
"$PY" sample_traces.py --n "$N" --tiers $TIERS --model "$MODEL"

if [ "$VAL" -eq 0 ]; then
  echo "== 3/3 score all traces"
  "$PY" score_traces.py --model "$MODEL"
else
  echo "== 3/3 SKIPPED: scorer validation did not pass; traces are saved in traces.jsonl"
fi

echo "== counts"
wc -l traces.jsonl scores.jsonl 2>/dev/null || true
echo "== done $(date)"
