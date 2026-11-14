#!/usr/bin/env bash
#SBATCH --job-name=rq3-family-prep
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=rq3-family-prepare-%j.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
export HF_HOME="/scratch/$USER/hf_cache"
export PYTHONUNBUFFERED=1
unset HF_HUB_OFFLINE
test -x "$HOME/envs/rq3-tests/bin/python"
if [ ! -x .venv-rq3-family/bin/python ]; then
  "$HOME/envs/rq3-tests/bin/python" -m venv .venv-rq3-family
fi
.venv-rq3-family/bin/python -m pip install 'torch==2.14.1' 'transformers>=5.20.2,<6' 'accelerate>=1.6,<2' 'matplotlib>=3.9,<4' pillow
out="artifacts/rq3-family-prepared-$SLURM_JOB_ID"
mkdir "$out"
.venv-rq3-family/bin/python -m pip freeze > "$out/pip-freeze.txt"
.venv-rq3-family/bin/python -u -m rq3.family_pilot prepare --output "$out/models.json"
echo "Pinned registry: $out/models.json"
