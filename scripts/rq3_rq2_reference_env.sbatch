#!/usr/bin/env bash
#SBATCH --job-name=rq3-ref-env
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=rq3-ref-env-%j.log

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
test -x .venv-rq3/bin/python
.venv-rq3/bin/python -m venv .venv-rq3-reference
ref_python="$PWD/.venv-rq3-reference/bin/python"
"$ref_python" -m pip install 'torch==2.14.1' 'transformers==5.20.2' 'accelerate>=1.6,<2'
"$ref_python" -c 'import torch, transformers; print(torch.__version__, transformers.__version__)'
echo RQ3_REFERENCE_ENV_READY
