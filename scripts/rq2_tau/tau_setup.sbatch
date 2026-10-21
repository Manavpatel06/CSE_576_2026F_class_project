#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p lightwork
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 0-01:00
#SBATCH -J tau_setup
#SBATCH -o /scratch/mnola361/rq2_runs/tau_setup_%j.log
set -e
export UV_CACHE_DIR=/scratch/$USER/uv_cache
ENV=/scratch/$USER/envs/rq2
$ENV/bin/pip install -q uv==0.12.23
export PATH=$ENV/bin:$PATH
uv --version
cd ~/cse576/CSE_576_2026F_class_project
bash scripts/bootstrap.sh
echo TAU_SETUP_DONE
