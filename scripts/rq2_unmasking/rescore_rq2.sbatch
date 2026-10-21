#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-01:00
#SBATCH -J rq2_rescore
#SBATCH -o /scratch/mnola361/rq2_runs/rescore_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
ENV=/scratch/$USER/envs/rq2
OUT=/scratch/$USER/rq2_runs/rescore_$SLURM_JOB_ID
mkdir -p $OUT && cp /scratch/$USER/rq2_runs/pilot_65723674/traces.jsonl $OUT/
cd ~/cse576/rq2
$ENV/bin/python -u rq2_unmask.py --model Qwen/Qwen3-14B --out $OUT --seeds 3 --stage unmask
cp $OUT/unmask.csv $OUT/traces.jsonl ~/cse576/rq2/
$ENV/bin/pip install -q matplotlib numpy
$ENV/bin/python plot_rq2.py unmask.csv rq2_pilot.png
echo RQ2_DONE $OUT
