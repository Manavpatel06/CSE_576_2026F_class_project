#!/usr/bin/env bash
#SBATCH --job-name=rq3-smoke
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=rq3-gpu-smoke-%j.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"

prepared="${1:-artifacts/rq3-prepared-66431579}"
python="$PWD/.venv-rq3/bin/python"
test -x "$python"
test -f "$prepared/snapshots.jsonl"
test -f "$prepared/model-revision.txt"
export HF_HOME="/scratch/$USER/hf_cache"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
export PYTHONUNBUFFERED=1
mkdir -p "$HF_HOME"

nvidia-smi
"$python" - <<'PY'
import torch
print("PyTorch:", torch.__version__, "CUDA build:", torch.version.cuda, flush=True)
if not torch.cuda.is_available():
    raise SystemExit("CUDA unavailable in the assigned GPU job. Inspect driver/runtime compatibility before changing the environment.")
print("GPU:", torch.cuda.get_device_name(0), flush=True)
probe = torch.ones(1, device="cuda") + 1
torch.cuda.synchronize()
print("CUDA execution probe:", probe.item(), flush=True)
PY

out="$PWD/artifacts/rq3-smoke-$SLURM_JOB_ID"
mkdir "$out"
revision="$(cat "$prepared/model-revision.txt")"
"$python" -m pip freeze > "$out/pip-freeze.txt"
nvidia-smi -q > "$out/gpu.txt"

"$python" -u -m rq3.cli evaluate \
  --snapshots "$prepared/snapshots.jsonl" \
  --model Qwen/Qwen3-14B --revision "$revision" \
  --limit 1 --ratios 0.5 --seeds 11 --length-controls natural \
  --output "$out/results.jsonl"

"$python" - "$out/results.jsonl" <<'PY'
import json
import sys
from pathlib import Path
rows = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
methods = {row["method"] for row in rows}
expected = {"original", "no_trace", "truncate", "truncate_end", "random"}
if len(rows) != 5 or methods != expected:
    raise SystemExit(f"Unexpected smoke coverage: {len(rows)} rows, {sorted(methods)}")
print("Smoke coverage: 1 snapshot, 5 conditions", flush=True)
PY
echo "Smoke results: $out"
echo RQ3_GPU_SMOKE_PASSED
