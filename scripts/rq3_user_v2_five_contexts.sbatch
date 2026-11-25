#!/usr/bin/env bash
#SBATCH --job-name=rq3-v2-five
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=96G
#SBATCH --time=02:00:00
#SBATCH --array=0-2%1
#SBATCH --output=rq3-v2-five-%A_%a.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
export HF_HOME="/scratch/$USER/hf_cache"
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
registry="${1:?Pass existing prepared models.json}"
test -f "$registry"
keys=(qwen14 qwen27 phi14)
key="${keys[$SLURM_ARRAY_TASK_ID]}"
nvidia-smi
.venv-rq3-family/bin/python -u -m rq3.family_pilot run \
  --lock "$registry" --model-key "$key" --prompt-protocol user-v2 \
  --point-ids t1_a0 t32_a0 t41_a2 t43_a1 t45_a0 \
  --temperature 0 --seed 0 --max-new-tokens 4096 \
  --output "artifacts/rq3-v2-five-$SLURM_ARRAY_JOB_ID/$key"
