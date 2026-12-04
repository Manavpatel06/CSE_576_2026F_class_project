#!/usr/bin/env bash
#SBATCH --job-name=rq3-summary
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=96G
#SBATCH --time=03:00:00
#SBATCH --array=0-1%2
#SBATCH --output=rq3-summary-%A_%a.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
export HF_HOME="/scratch/$USER/hf_cache"
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
registry="${1:?Pass cached models.json}"
source_root="${2:?Pass completed five-context artifact root}"
keys=(qwen14 qwen27)
key="${keys[$SLURM_ARRAY_TASK_ID]}"
test -f "$registry"
test -f "$source_root/$key/snapshots.jsonl"
test -f "$source_root/$key/controls/results.jsonl"
nvidia-smi
.venv-rq3-family/bin/python -u -m rq3.summary_finish \
  --lock "$registry" --source "$source_root/$key" --target-key "$key" \
  --output "artifacts/rq3-summary-$SLURM_ARRAY_JOB_ID/$key"
