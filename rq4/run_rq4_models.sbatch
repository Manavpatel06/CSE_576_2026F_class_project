#!/bin/bash
# RQ4 on another model, same 30 decision points as the Qwen3-14B run.
# Submit from the repo root, once per model:
#   mkdir -p rq4/logs
#   sbatch --export=ALL,MODEL=Qwen/Qwen3.6-27B rq4/run_rq4_models.sbatch
#   sbatch --export=ALL,MODEL=microsoft/Phi-4-reasoning rq4/run_rq4_models.sbatch
#   sbatch --export=ALL,MODEL=openai/gpt-oss-20b rq4/run_rq4_models.sbatch
# Both steps resume where they stopped, so if a job hits the time limit just submit it again.
#SBATCH -J rq4m
#SBATCH -p public
#SBATCH -q class
#SBATCH -A class_cse57669240fall2026
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -t 0-2
#SBATCH -o rq4/logs/rq4m.%j.out
#SBATCH -e rq4/logs/rq4m.%j.err
#SBATCH --mail-type=END,FAIL

set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODEL=${MODEL:?set MODEL, e.g. sbatch --export=ALL,MODEL=Qwen/Qwen3.6-27B rq4/run_rq4_models.sbatch}
ENV=${ENV:-rq4m}
export HF_HOME=${HF_HOME:-/scratch/$USER/hf_cache}
export HF_HUB_OFFLINE=1          # weights were downloaded beforehand; never hit the network mid-job
export USE_HUB_KERNELS=NO        # plain PyTorch kernels (no Hub downloads), same as the RQ3 pilot
export PYTHONUNBUFFERED=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True  # long GPT-OSS prompts: avoid OOM from fragmentation

echo "== $(date) on $(hostname): model=$MODEL env=$ENV"
nvidia-smi --query-gpu=name,memory.total --format=csv

module load mamba/latest
source activate "$ENV"
cd rq4

echo "== 1/4 the model writes its own reasoning at each decision point"
python own_reasoning.py --model "$MODEL"

echo "== 2/4 score all nine conditions"
python run_rq4.py --model "$MODEL" --scorer auto

echo "== 3/4 per-model summary"
python analyze.py --model "$MODEL"

echo "== 4/4 compare with the other models and write worked examples"
python compare_models.py
python make_example.py --snapshot t14_a1 --snapshot t27_a0   # same two points for every model

echo "== done $(date)"
