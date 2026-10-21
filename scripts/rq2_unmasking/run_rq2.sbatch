#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-01:30
#SBATCH -J rq2_unmask
#SBATCH -o /scratch/mnola361/rq2_runs/rq2_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
ENV=/scratch/$USER/envs/rq2
OUT=/scratch/$USER/rq2_runs/pilot_$SLURM_JOB_ID
cd ~/cse576/rq2
$ENV/bin/python build_points.py
nvidia-smi --query-gpu=name,memory.total --format=csv
$ENV/bin/python -u rq2_unmask.py --model Qwen/Qwen3-14B --out $OUT --seeds 3
cp $OUT/unmask.csv $OUT/traces.jsonl ~/cse576/rq2/ 2>/dev/null || true
echo RQ2_DONE $OUT
