#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -t 0-08:00
#SBATCH -o /scratch/mnola361/rq2_runs/%x_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
ENV=$HOME/envs/rq2
TAG=${MODEL#Qwen/}
OUT=/scratch/$USER/rq2_runs/multi_${TAG}_$SLURM_JOB_ID
mkdir -p $OUT
cd ~/cse576/rq2
nvidia-smi --query-gpu=name,memory.total --format=csv
$ENV/bin/python -u rq2_unmask.py --model $MODEL --points tau_decision_points.jsonl --tools tau_tools.json --policy tau_policy.md --out $OUT --seeds 1 --max_steps 12 --max_margin 8
mkdir -p multi
cp $OUT/screen.csv multi/screen_$TAG.csv; cp $OUT/unmask.csv multi/unmask_$TAG.csv; cp $OUT/traces.jsonl multi/traces_$TAG.jsonl
$ENV/bin/python plot_rq2.py multi/unmask_$TAG.csv multi/rq2_$TAG.png > multi/summary_$TAG.txt; cat multi/summary_$TAG.txt
echo MULTI_DONE $TAG
