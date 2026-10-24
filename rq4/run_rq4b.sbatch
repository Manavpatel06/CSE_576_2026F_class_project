#!/bin/bash
# RQ4 follow-up on Sol: reasoning written while the helper is visible.
# Needs the main run's rq4/data/snapshots.jsonl and rq4/results/rq4_scores.csv.
# Submit from the repo root:   mkdir -p rq4/logs && sbatch rq4/run_rq4b.sbatch
#SBATCH -J rq4b
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-2
#SBATCH -o rq4/logs/rq4b.%j.out
#SBATCH -e rq4/logs/rq4b.%j.err
#SBATCH --mail-type=END,FAIL

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODEL=${MODEL:-Qwen/Qwen3-14B}
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_OFFLINE=1
export PYTHONUNBUFFERED=1

echo "== $(date) on $(hostname): model=$MODEL"
module load mamba/latest
source activate rq4
cd rq4

echo "== 1/2 generate reasoning with/without helper and score"
python run_helper_reasoning.py --model "$MODEL"

echo "== 2/2 analyze"
python analyze.py

echo "== done $(date)"
