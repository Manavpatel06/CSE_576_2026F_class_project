#!/usr/bin/env bash
#SBATCH --job-name=rq3-phi-diag
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=96G
#SBATCH --time=01:00:00
#SBATCH --output=rq3-phi-diagnostic-%j.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
export HF_HOME="/scratch/$USER/hf_cache"
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
registry="${1:?Pass the existing prepared models.json}"
test -f "$registry"
nvidia-smi
.venv-rq3-family/bin/python -u -m rq3.family_pilot run \
  --lock "$registry" --model-key phi14 \
  --output "artifacts/rq3-phi-diagnostic-$SLURM_JOB_ID" \
  --temperature 0.8 --top-p 0.95 --top-k 50 --seed 0 --max-new-tokens 4096
