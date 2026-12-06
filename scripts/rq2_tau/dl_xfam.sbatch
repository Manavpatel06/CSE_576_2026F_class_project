#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 0-03:00
#SBATCH -o /scratch/mnola361/rq2_runs/%x_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
ENV=$HOME/envs/rq2
$ENV/bin/python -c "import transformers; print('transformers', transformers.__version__)"
$ENV/bin/python - <<'PY'
from huggingface_hub import snapshot_download, HfApi
api = HfApi()
lines = []
for m in ["openai/gpt-oss-20b", "microsoft/Phi-4-reasoning"]:
    sha = api.model_info(m).sha
    snapshot_download(m, revision=sha, ignore_patterns=["original/*", "metal/*", "*.pth"])
    lines.append(f"{m} {sha}")
    print("downloaded", m, sha, flush=True)
open("/home/mnola361/cse576/rq2/xfam_MODEL_REVISIONS.txt", "w").write("\n".join(lines) + "\n")
PY
echo DL_DONE
