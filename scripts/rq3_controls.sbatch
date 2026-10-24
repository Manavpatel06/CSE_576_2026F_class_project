#!/usr/bin/env bash
#SBATCH --job-name=rq3-controls
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=rq3-controls-%j.log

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
out="$PWD/artifacts/rq3-controls-$SLURM_JOB_ID"
mkdir "$out"
export MPLCONFIGDIR="$out/matplotlib"
mkdir "$MPLCONFIGDIR"

nvidia-smi
"$rq3_python" - <<'PY'
import torch
if not torch.cuda.is_available():
    raise SystemExit("CUDA unavailable; inspect the allocation and runtime.")
probe = torch.ones(1, device="cuda") + 1
torch.cuda.synchronize()
print("CUDA probe:", probe.item(), "GPU:", torch.cuda.get_device_name(0), flush=True)
PY
revision="$(cat "$prepared/model-revision.txt")"
printf '%s\n' "$revision" > "$out/model-revision.txt"
git rev-parse HEAD > "$out/code-commit.txt"
sha256sum "$prepared/snapshots.jsonl" > "$out/input-sha256.txt"
"$rq3_python" -m pip freeze > "$out/pip-freeze.txt"
nvidia-smi -q > "$out/gpu.txt"

"$rq3_python" -u -m rq3.cli evaluate \
  --snapshots "$prepared/snapshots.jsonl" \
  --model Qwen/Qwen3-14B --revision "$revision" \
  --ratios 0.5 0.25 --seeds 11 22 33 44 55 \
  --length-controls natural padded \
  --output "$out/results.jsonl"

"$rq3_python" - "$prepared/snapshots.jsonl" "$out/results.jsonl" <<'PY'
import json
import math
import sys
from collections import Counter
from pathlib import Path
points = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
rows = [json.loads(line) for line in Path(sys.argv[2]).read_text().splitlines()]
expected = {(s["snapshot_id"], control): 16 for s in points for control in ("natural", "padded")}
actual = Counter((r["snapshot_id"], r["length_control"]) for r in rows)
if actual != expected:
    raise SystemExit("Incomplete snapshot/condition coverage")
for r in rows:
    lp = r["candidate_logp"]
    if len(lp) != 14 or not all(math.isfinite(v) for v in lp):
        raise SystemExit("Invalid candidate distribution")
    if abs(sum(math.exp(v) for v in lp) - 1) > 1e-5:
        raise SystemExit("Candidate probabilities do not sum to one")
print(f"Validated {len(rows)} condition rows across {len(points)} snapshots", flush=True)
PY

"$rq3_python" -m rq3.cli report --results "$out/results.jsonl" --output "$out/report"
echo "Control results: $out"
echo RQ3_CONTROLS_PASSED
