#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p lightwork
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 0-03:00
#SBATCH -J dl_qwen3
#SBATCH -o /scratch/mnola361/rq2_runs/dl_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
ENV=$HOME/envs/rq2
for M in Qwen/Qwen3-4B Qwen/Qwen3-8B Qwen/Qwen3-32B; do
$ENV/bin/python -c "import sys; from huggingface_hub import snapshot_download as s; print(sys.argv[1], s(sys.argv[1], allow_patterns=['*.json','*.safetensors','*.txt','*.model']))" $M
done
echo DL_DONE
