#!/usr/bin/env bash
#SBATCH --job-name=rq3-cached
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=rq3-cached-%j.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
prepared="${1:-artifacts/rq3-prepared-66431579}"
mode="${2:-pilot}"
rq3_python="$PWD/.venv-rq3/bin/python"
test -x "$rq3_python"
test -f "$prepared/snapshots.jsonl"
test -f "$prepared/model-revision.txt"
export HF_HOME="/scratch/$USER/hf_cache"
export HF_HUB_OFFLINE=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export PYTHONUNBUFFERED=1
export MPLBACKEND=Agg

case "$mode" in
  pilot)
    out="$PWD/artifacts/rq3-cached-pilot-$SLURM_JOB_ID"
    args=(--limit 1 --ratios 0.5 --seeds 11 --length-controls natural)
    marker=RQ3_CACHED_PILOT_PASSED
    ;;
  full)
    out="${3:-$PWD/artifacts/rq3-cached-controls-v1}"
    args=(--ratios 0.5 0.25 --seeds 11 22 33 44 55 --length-controls natural padded)
    marker=RQ3_CACHED_CONTROLS_PASSED
    ;;
  *)
    echo "Mode must be pilot or full" >&2
    exit 2
    ;;
esac
mkdir -p "$out"
export MPLCONFIGDIR="$out/matplotlib-$SLURM_JOB_ID"
mkdir -p "$MPLCONFIGDIR"
nvidia-smi
"$rq3_python" - <<'PY'
import torch
if not torch.cuda.is_available():
    raise SystemExit("CUDA unavailable")
probe = torch.ones(1, device="cuda") + 1
torch.cuda.synchronize()
print("CUDA probe:", probe.item(), "GPU:", torch.cuda.get_device_name(0), flush=True)
PY
revision="$(cat "$prepared/model-revision.txt")"
git rev-parse HEAD > "$out/code-commit-$SLURM_JOB_ID.txt"
sha256sum "$prepared/snapshots.jsonl" > "$out/input-sha256-$SLURM_JOB_ID.txt"
"$rq3_python" -m pip freeze > "$out/pip-freeze-$SLURM_JOB_ID.txt"
nvidia-smi -q > "$out/gpu-$SLURM_JOB_ID.txt"

"$rq3_python" -u -m rq3.checkpoint \
  --snapshots "$prepared/snapshots.jsonl" --run-dir "$out" \
  --model Qwen/Qwen3-14B --revision "$revision" --verify-cache "${args[@]}"

"$rq3_python" -m rq3.cli report --results "$out/results.jsonl" --output "$out/report"
echo "Cached results: $out"
echo "$marker"
