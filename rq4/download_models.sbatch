#!/bin/bash
# Download model checkpoints and check their chat formats. CPU only. Submit from the repo root:
#   mkdir -p rq4/logs && sbatch rq4/download_models.sbatch                                   # all models
#   sbatch --export=ALL,MODEL=openai/gpt-oss-20b rq4/download_models.sbatch                  # one model
#SBATCH -J rq4dl
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 0-2
#SBATCH -o rq4/logs/rq4dl.%j.out
#SBATCH -e rq4/logs/rq4dl.%j.err

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export PYTHONUNBUFFERED=1
unset HF_HUB_OFFLINE

module load mamba/latest
source activate "${ENV:-rq4m}"
cd rq4
python download_models.py ${MODEL:+--model "$MODEL"}
echo "== done $(date)"
