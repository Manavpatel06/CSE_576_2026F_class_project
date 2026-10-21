#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-01:00
#SBATCH -J tau_control
#SBATCH -o /scratch/mnola361/rq2_runs/tau_control_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
cd ~/cse576/rq2
$HOME/envs/rq2/bin/python -u rq2_control.py --out tau_control.csv
echo TAU_CONTROL_DONE
