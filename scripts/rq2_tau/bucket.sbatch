#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-08:00
#SBATCH -J rq2_bucket
#SBATCH -o /scratch/mnola361/rq2_runs/%x_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
ENV=$HOME/envs/rq2
OUT=/scratch/$USER/rq2_runs/bucket_$SLURM_JOB_ID
mkdir -p $OUT bucket
cd ~/cse576/rq2
$ENV/bin/python -u rq2_unmask.py --model Qwen/Qwen3-14B --points tau_decision_points.jsonl --tools tau_tools.json --policy tau_policy.md --out $OUT --seeds 1 --max_steps 12
cp $OUT/unmask.csv bucket/unmask_all14B.csv; cp $OUT/traces.jsonl bucket/traces_all14B.jsonl; cp $OUT/screen.csv bucket/screen_all14B.csv 2>/dev/null || true
echo BUCKET_DONE
