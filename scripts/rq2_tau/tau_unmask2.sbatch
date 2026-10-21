#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-02:30
#SBATCH -J tau_unmask2
#SBATCH -o /scratch/mnola361/rq2_runs/tau_unmask2_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
ENV=$HOME/envs/rq2
OUT=/scratch/$USER/rq2_runs/tau_66249245
cd ~/cse576/rq2
$ENV/bin/python -u rq2_unmask.py --model Qwen/Qwen3-14B --points tau_decision_points.jsonl --tools tau_tools.json --policy tau_policy.md --out $OUT --seeds 1 --max_steps 12 --stage unmask
cp $OUT/screen.csv tau_screen.csv; cp $OUT/unmask.csv tau_unmask.csv; cp $OUT/traces.jsonl tau_traces.jsonl
$ENV/bin/python plot_rq2.py tau_unmask.csv tau_rq2.png > tau_summary.txt; cat tau_summary.txt
echo TAU_UNMASK2_DONE
