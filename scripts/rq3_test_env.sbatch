#!/usr/bin/env bash
#SBATCH --job-name=rq3-test-env
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=00:20:00
#SBATCH --output=rq3-test-env-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the class repository root}"
module load mamba/latest
RQ3_TEST_ENV="$HOME/envs/rq3-tests"
if [[ ! -x "$RQ3_TEST_ENV/bin/python" ]]; then
  mamba create -y -p "$RQ3_TEST_ENV" python=3.12 pip
fi
"$RQ3_TEST_ENV/bin/python" -m pip install -r rq3/requirements-tests.txt
"$RQ3_TEST_ENV/bin/python" -c 'import sys, numpy, matplotlib; print(sys.version); print("numpy",numpy.__version__,"matplotlib",matplotlib.__version__)'
echo RQ3_TEST_ENV_READY
