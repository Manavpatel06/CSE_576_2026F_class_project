#!/bin/bash
# RQ4 full run on Sol: export -> snapshots -> scoring -> analysis.
# Submit from the repo root:   mkdir -p rq4/logs && sbatch rq4/run_rq4.sbatch
# Options:                     sbatch --export=ALL,N=40,MODEL=Qwen/Qwen3-8B rq4/run_rq4.sbatch
#SBATCH -J rq4
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-2
#SBATCH -o rq4/logs/rq4.%j.out
#SBATCH -e rq4/logs/rq4.%j.err
#SBATCH --mail-type=END,FAIL

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODEL=${MODEL:-Qwen/Qwen3-14B}
N=${N:-30}
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_OFFLINE=1          # weights are already in scratch; never hit the network mid-job
export PYTHONUNBUFFERED=1         # print progress to the log immediately
export TAU2_DATA_DIR=$PWD/vendor/tau2-bench/data

echo "== $(date) on $(hostname): model=$MODEL snapshots=$N"
nvidia-smi --query-gpu=name,memory.total --format=csv

echo "== 1/4 export airline data (benchmark env, CPU)"
vendor/tau2-bench/.venv/bin/python rq4/export_airline.py

module load mamba/latest
source activate rq4
cd rq4

echo "== 2/4 build snapshots (own reasoning at each decision point)"
python build_snapshots.py --model "$MODEL" --max-snapshots "$N"

echo "== 3/4 score all conditions"
python run_rq4.py --model "$MODEL" --verify

echo "== 4/4 analyze"
python analyze.py

echo "== done $(date)"
