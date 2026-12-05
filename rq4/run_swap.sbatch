#!/bin/bash
# RQ4 order test: the helper block moved from before the model's reasoning to right after it.
# Needs the model's main RQ4 run (rq4_scores.csv, run_info.json) in its results folder.
# Submit from the repo root, once per model:
#   mkdir -p rq4/logs
#   sbatch --export=ALL,RESCORE=1 rq4/run_swap.sbatch                       # Qwen3-14B
#   sbatch --export=ALL,MODEL=Qwen/Qwen3.6-27B rq4/run_swap.sbatch
# RESCORE=1 scores the helper-before conditions again in the same job. Use it for Qwen3-14B,
# whose main run was made in October in another environment, so both orders match exactly.
# Resumes where it stopped, so if a job hits the time limit just submit it again.
#SBATCH -J rq4swap
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -t 0-2
#SBATCH -o rq4/logs/rq4swap.%j.out
#SBATCH -e rq4/logs/rq4swap.%j.err
#SBATCH --mail-type=END,FAIL

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODEL=${MODEL:-Qwen/Qwen3-14B}
ENV=${ENV:-rq4m}
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_OFFLINE=1          # weights were downloaded beforehand; never hit the network mid-job
export USE_HUB_KERNELS=NO        # plain PyTorch kernels (no Hub downloads), same as the main runs
export PYTHONUNBUFFERED=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True  # long GPT-OSS prompts: avoid OOM from fragmentation

echo "== $(date) on $(hostname): order test, model=$MODEL env=$ENV"
nvidia-smi --query-gpu=name,memory.total --format=csv

module load mamba/latest
source activate "$ENV"
cd rq4

echo "== 1/2 score the four helper-after-reasoning conditions"
python run_swap.py --model "$MODEL" ${RESCORE:+--rescore-before}

echo "== 2/2 compare the two orders (every model that has an order test so far)"
python analyze_swap.py

echo "== done $(date)"
