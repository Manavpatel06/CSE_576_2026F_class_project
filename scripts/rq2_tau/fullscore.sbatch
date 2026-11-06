#!/bin/bash
#SBATCH -A class_cse57669240fall2026
#SBATCH -q class
#SBATCH -p public
#SBATCH -G a100:1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 0-04:00
#SBATCH -J rq2_fullscore
#SBATCH -o /scratch/mnola361/rq2_runs/%x_%j.log
set -e
export HF_HOME=/scratch/$USER/hf_cache
export HF_HUB_OFFLINE=1
ENV=$HOME/envs/rq2
cd ~/cse576/rq2
mkdir -p fullscore
for MODE in cached full; do
  OUT=/scratch/$USER/rq2_runs/fullscore_${MODE}_$SLURM_JOB_ID; mkdir -p $OUT; cp tau_traces.jsonl $OUT/traces.jsonl
  S=rq2_unmask.py; [ $MODE = full ] && S=rq2_unmask_full.py
  $ENV/bin/python -u $S --model Qwen/Qwen3-14B --points tau_decision_points.jsonl --tools tau_tools.json --policy tau_policy.md --out $OUT --seeds 1 --max_steps 4 --stage unmask
  cp $OUT/unmask.csv fullscore/unmask_14B_$MODE.csv
done
$ENV/bin/python analyze_multi.py fullscore/unmask_14B_cached.csv fullscore/unmask_14B_full.csv > fullscore/compare.txt
$ENV/bin/python - >> fullscore/compare.txt <<'PY'
import csv
k = lambda r: (r['id'], r['order'], r['seed'], r['k'])
A = {k(r): r for r in csv.DictReader(open('fullscore/unmask_14B_cached.csv'))}
B = {k(r): r for r in csv.DictReader(open('fullscore/unmask_14B_full.csv'))}
d = [abs(float(A[x]['p_gold']) - float(B[x]['p_gold'])) for x in A if x in B]
flip = sum(A[x]['argmax'] != B[x]['argmax'] for x in A if x in B)
for o in ['no_trace']:
    dd = [abs(float(A[x]['p_gold']) - float(B[x]['p_gold'])) for x in A if x in B and x[1] == o]
    print(o, 'mean |dP| =', round(sum(dd)/len(dd), 4), 'max =', round(max(dd), 4))
print('all rows', len(d), 'mean |dP(gold)| =', round(sum(d)/len(d), 4), 'max =', round(max(d), 4), 'argmax flips =', flip)
PY
cat fullscore/compare.txt
echo FULLSCORE_DONE
