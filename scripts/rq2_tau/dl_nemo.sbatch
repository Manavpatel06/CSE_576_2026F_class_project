#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 0-02:00
#SBATCH -o /scratch/mnola361/rq2_runs/%x_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
$HOME/envs/rq2/bin/python - <<'PY'
from huggingface_hub import snapshot_download, HfApi
m = "nvidia/Llama-3.1-Nemotron-Nano-8B-v1"
sha = HfApi().model_info(m).sha
snapshot_download(m, ignore_patterns=["*.pth", "original/*"])
open("/home/mnola361/cse576/rq2/xfam_MODEL_REVISIONS.txt", "a").write(f"{m} {sha}\n")
print("downloaded", m, sha)
PY
echo DL_DONE
