"""
Analyzes first-step argument consistency across trials.
Identifies tasks where tool name is consistent but arguments vary,
and shows which argument values correlate with passing vs failing.
"""
import json
from collections import Counter, defaultdict

d = json.load(open('vendor/tau2-bench/data/simulations/ishita_airline_baseline_think/results.json'))

def first_tool_and_args(s):
    for m in s['messages']:
        if m.get('role') == 'assistant' and m.get('tool_calls'):
            tc = m['tool_calls'][0]
            name = tc['name']
            args = tc.get('arguments', {})
            if isinstance(args, str):
                try: args = json.loads(args)
                except: pass
            args_str = json.dumps(args, sort_keys=True) if isinstance(args, dict) else str(args)
            return name, args_str
    return None, None

tasks = defaultdict(list)
for s in d['simulations']:
    tasks[str(s['task_id'])].append(s)

rows = []
for tid in sorted(tasks, key=int):
    sims = tasks[tid]
    rewards = [(s.get('reward_info') or {}).get('reward', 0) for s in sims]
    pass_rate = sum(1 for r in rewards if r and r >= 0.999) / len(rewards)

    names, args = [], []
    for s in sims:
        n, a = first_tool_and_args(s)
        names.append(n)
        args.append(a)

    name_calls = [n for n in names if n]
    arg_calls  = [(n, a) for n, a in zip(names, args) if n]

    tool_consist = Counter(name_calls).most_common(1)[0][1] / len(sims) if name_calls else 0
    arg_consist  = Counter(arg_calls).most_common(1)[0][1] / len(sims) if arg_calls else 0

    diverge = "none"
    if tool_consist < 1.0:
        diverge = "tool_name"
    elif arg_consist < 1.0:
        diverge = "args_only"

    rows.append({
        'task_id': tid,
        'pass_rate': pass_rate,
        'tool_consist': tool_consist,
        'arg_consist': arg_consist,
        'diverges_at': diverge,
    })

import csv, os
os.makedirs('reports', exist_ok=True)
with open('reports/arg_consistency_14b.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['task_id','pass_rate','tool_consist','arg_consist','diverges_at'])
    w.writeheader()
    w.writerows(rows)

# summary
none_tasks = [r for r in rows if r['diverges_at'] == 'none']
args_tasks = [r for r in rows if r['diverges_at'] == 'args_only']
tool_tasks = [r for r in rows if r['diverges_at'] == 'tool_name']

print(f"fully consistent (none):  {len(none_tasks)} tasks")
print(f"args vary only:           {len(args_tasks)} tasks")
print(f"tool name varies:         {len(tool_tasks)} tasks")
print()
print("args_only tasks:")
for r in args_tasks:
    print(f"  task {int(r['task_id']):>2}  pass={r['pass_rate']:.2f}")
print()
print("wrote reports/arg_consistency_14b.csv")
