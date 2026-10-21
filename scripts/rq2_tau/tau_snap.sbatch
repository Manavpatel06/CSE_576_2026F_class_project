#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p lightwork
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 0-00:30
#SBATCH -J tau_snap
#SBATCH -o /scratch/mnola361/rq2_runs/tau_snap_%j.log
set -e
R=~/cse576/CSE_576_2026F_class_project
export TAU2_DATA_DIR=$R/vendor/tau2-bench/data
export LITELLM_LOCAL_MODEL_COST_MAP=True
export PYTHON_DOTENV_DISABLED=1
cd ~/cse576/rq2
$R/vendor/tau2-bench/.venv/bin/python build_tau_snapshots.py .
head -c 600 tau_snapshots.jsonl; echo; wc -l tau_snapshots.jsonl
