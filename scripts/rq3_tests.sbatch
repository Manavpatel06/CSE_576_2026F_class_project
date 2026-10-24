#!/usr/bin/env bash
#SBATCH --job-name=rq3-tests
#SBATCH --partition=public
#SBATCH --qos=class
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=rq3-tests-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the class repository root}"
RQ3_TEST_PYTHON="${RQ3_TEST_PYTHON:-$HOME/envs/rq3-tests/bin/python}"
if [[ ! -x "$RQ3_TEST_PYTHON" ]]; then
  echo 'Test environment missing. Submit scripts/rq3_test_env.sbatch first.' >&2
  exit 1
fi
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-2}"
export MPLCONFIGDIR="$SLURM_SUBMIT_DIR/artifacts/matplotlib-${SLURM_JOB_ID}"
mkdir -p "$MPLCONFIGDIR"
"$RQ3_TEST_PYTHON" -m unittest discover -s tests -p 'test_rq3*.py' -v
echo RQ3_OFFLINE_TESTS_PASSED
