#!/usr/bin/env bash
#SBATCH --job-name=rq3-fp32
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=rq3-fp32-%j.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
prepared="${1:-artifacts/rq3-prepared-66431579}"
rq3_python="$PWD/.venv-rq3/bin/python"
test -x "$rq3_python"
test -f "$prepared/snapshots.jsonl"
test -f "$prepared/model-revision.txt"
export HF_HOME="/scratch/$USER/hf_cache"
export HF_HUB_OFFLINE=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export PYTHONUNBUFFERED=1
export MPLBACKEND=Agg
out="$PWD/artifacts/rq3-fp32-pilot-$SLURM_JOB_ID"
mkdir "$out"
export MPLCONFIGDIR="$out/matplotlib"
mkdir "$MPLCONFIGDIR"
nvidia-smi
"$rq3_python" - <<'PY'
import torch
if not torch.cuda.is_available():
    raise SystemExit("CUDA unavailable")
if torch.cuda.get_device_properties(0).total_memory < 75 * 1024**3:
    raise SystemExit("FP32 diagnostic requires an 80GB GPU; no model loaded.")
print("GPU:", torch.cuda.get_device_name(0), flush=True)
print("Diagnostic only: FP32 weights/computation and math SDPA; unchanged model revision and probability tolerance.", flush=True)
PY
revision="$(cat "$prepared/model-revision.txt")"
git rev-parse HEAD > "$out/code-commit.txt"
"$rq3_python" -m pip freeze > "$out/pip-freeze.txt"
nvidia-smi -q > "$out/gpu.txt"

"$rq3_python" -u -m rq3.checkpoint \
  --snapshots "$prepared/snapshots.jsonl" --run-dir "$out" \
  --model Qwen/Qwen3-14B --revision "$revision" \
  --backend rq3.cached_hf:create_fp32_backend --verify-cache \
  --cache-probability-atol 0.0001 \
  --limit 1 --ratios 0.5 --seeds 11 --length-controls natural

"$rq3_python" -m rq3.cli report --results "$out/results.jsonl" --output "$out/report"
echo "Diagnostic results: $out"
echo RQ3_FP32_PILOT_PASSED
