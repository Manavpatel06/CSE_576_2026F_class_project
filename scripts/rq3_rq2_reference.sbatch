#!/usr/bin/env bash
#SBATCH --job-name=rq3-reference
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --gpus=a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=00:30:00
#SBATCH --output=rq3-reference-%j.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
export HF_HOME="/scratch/$USER/hf_cache"
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
test -x .venv-rq3-reference/bin/python
git cat-file -e 8731f268d86a39e27b6730bab902139bf041223c^{commit}
.venv-rq3-reference/bin/python -u -m rq3.check_rq2_reference \
  --output "artifacts/rq3-reference-$SLURM_JOB_ID/checks.json"
