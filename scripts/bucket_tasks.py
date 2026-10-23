import csv, json, os, sys
from collections import defaultdict
from math import comb

save = sys.argv[1] if len(sys.argv) > 1 else "ishita_airline_baseline_think"
min_n = int(sys.argv[2]) if len(sys.argv) > 2 else 4
d = json.load(open(f"vendor/tau2-bench/data/simulations/{save}/results.json"))

runs = defaultdict(list)
for s in d["simulations"]:
    r = (s.get("reward_info") or {}).get("reward")
    runs[str(s["task_id"])].append((s["trial"], r, str(s["termination_reason"])))

key = lambda t: (0, int(t)) if t.isdigit() else (1, t)
rows = []
for t in sorted(runs, key=key):
    rs = runs[t]
    n = len(rs)
    c = sum(1 for _, r, _ in rs if r is not None and r >= 0.999)
    abnormal = sum(1 for _, _, tr in rs if "user_stop" not in tr.lower())
    rate = c / n
    if n < min_n:
        bucket = f"insufficient (n<{min_n})"
    elif rate >= 0.75:
        bucket = "mostly_pass"
    elif rate <= 0.25:
        bucket = "mostly_fail"
    else:
        bucket = "flaky"
    rows.append([t, n, c, round(rate, 2), abnormal, bucket])

for r in rows:
    print(*r, sep="\t")

print("\nbucket counts:")
for b in sorted({r[5] for r in rows}):
    print(" ", b, sum(1 for r in rows if r[5] == b))

for k in range(1, 5):
    vals = [comb(r[2], k) / comb(r[1], k) for r in rows if r[1] >= k]
    if vals:
        print(f"pass^{k}: {sum(vals)/len(vals):.3f} over {len(vals)} tasks")

try:
    all_ids = {str(t["id"]) for t in d["tasks"]}
    print("tasks with no results yet:", sorted(all_ids - set(runs), key=key))
except Exception as e:
    print("could not list missing tasks:", e)

os.makedirs("reports", exist_ok=True)
out = f"reports/airline_buckets_{save}.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["task_id", "n_runs", "n_pass", "pass_rate", "abnormal_ends", "bucket"])
    w.writerows(rows)
print("wrote", out)
