#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p lightwork
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 0-01:00
#SBATCH -J home_env
#SBATCH -o /scratch/mnola361/rq2_runs/home_env_%j.log
set -e
module load mamba/latest
ENV=$HOME/envs/rq2
[ -d $ENV ] || mamba create -y -p $ENV python=3.11 pip
$ENV/bin/pip install -q --no-cache-dir torch transformers accelerate matplotlib numpy
echo import; time $ENV/bin/python -c 'import torch, transformers; print(torch.__version__, transformers.__version__)'
du -sh $ENV
echo HOME_ENV_DONE
