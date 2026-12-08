"""Report statistics for the RQ1 prefix experiment, in the report's notation (CPU only).

For each kept fraction f of a sampled trace R (prefix T = first f of R, cut at a sentence end):
  pi_0 = tool distribution after the full trace R, pi_T = after the prefix only
  Delta_T = q_0 - q_T  with q = P(gold)            (positive: the removed part helped)
  D_T     = KL(pi_0 || pi_T) over the 14 tools     (nats)
  settled = share of traces whose top tool at f equals their full-trace top tool
Means are over traces; 95% percentile bootstrap intervals resample decision points (5,000 resamples).
Truncated traces are excluded (as in prefix_traces.py).

  python prefix_report_stats.py
"""
import argparse
import json
import math
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def kl(lp0, lpt):
    return sum(math.exp(lp0[a]) * (lp0[a] - lpt[a]) for a in lp0)


def boot(groups, stat, B=5000, seed=0):
    """groups: list of per-point lists of trace values. Trace-weighted mean, cluster bootstrap by point."""
    def mean(gs):
        vals = [v for g in gs for v in g]
        return sum(vals) / len(vals)
    rng = random.Random(seed)
    est = mean(groups)
    reps = sorted(mean([groups[rng.randrange(len(groups))] for _ in groups]) for _ in range(B))
    return est, reps[int(0.025 * B)], reps[int(0.975 * B) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix-scores", default=str(HERE / "prefix_scores.jsonl"))
    ap.add_argument("--scores", default=str(HERE / "scores.jsonl"))
    args = ap.parse_args()

    full = {(r["id"], r["draw"]): r for r in jsonl(args.scores) if r["kind"] == "draw"}
    ctx = {r["id"]: r for r in jsonl(args.scores) if r["kind"] == "ctx"}
    rows = defaultdict(dict)
    for r in jsonl(args.prefix_scores):
        rows[(r["id"], r["draw"])][r["frac"]] = r
    keys = [k for k in rows if k in full]
    tops = defaultdict(set)
    for k in keys:
        tops[k[0]].add(full[k]["top_tool"])
    split = {p for p, s in tops.items() if len(s) > 1}
    print(f"{len(keys)} traces at {len(tops)} points ({len(split)} split)")

    subsets = {
        "all traces": lambda k: True,
        "points where traces agree": lambda k: k[0] not in split,
        "points where traces split": lambda k: k[0] in split,
        "traces ending on gold": lambda k: full[k]["top_is_gt"],
        "traces ending off gold": lambda k: not full[k]["top_is_gt"],
    }
    for name, keep in subsets.items():
        ks = [k for k in keys if keep(k)]
        print(f"\n-- {name} (n={len(ks)} traces, {len({k[0] for k in ks})} points)")
        for f in (0.0, 0.25, 0.5, 0.75):
            per = defaultdict(lambda: {"d": [], "kl": [], "s": [], "q": []})
            for k in ks:
                r0 = full[k]
                rt = ctx[k[0]] if f == 0.0 else rows[k].get(f)
                if rt is None:
                    continue
                g = r0["gt_tool"]
                per[k[0]]["d"].append(math.exp(r0["logp"][g]) - math.exp(rt["logp"][g]))
                per[k[0]]["kl"].append(kl(r0["logp"], rt["logp"]))
                per[k[0]]["s"].append(1.0 if rt["top_tool"] == r0["top_tool"] else 0.0)
                per[k[0]]["q"].append(math.exp(rt["logp"][g]))
            pts = list(per.values())
            out = []
            for key, label in (("q", "P(gold)"), ("d", "Delta_T"), ("kl", "D_T"), ("s", "settled")):
                e, lo, hi = boot([p[key] for p in pts], None)
                out.append(f"{label} {e:.3f} [{lo:.3f}, {hi:.3f}]")
            print(f"  {int(f * 100):>3d}%  " + " | ".join(out))


if __name__ == "__main__":
    main()
