"""Summarise + plot RQ2 pilot results from unmask.csv."""
import csv, sys, collections
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

path = sys.argv[1] if len(sys.argv) > 1 else "unmask.csv"
out = sys.argv[2] if len(sys.argv) > 2 else "rq2_pilot.png"
rows = list(csv.DictReader(open(path)))
for r in rows:
    for k in ("k", "n"): r[k] = int(r[k])
    for k in ("frac", "p_gold", "kl_vs_full", "margin"): r[k] = float(r[k])
ids = sorted({r["id"] for r in rows})
grid = np.linspace(0, 1, 21)


def curve(i, order, key):
    base = [r for r in rows if r["id"] == i and r["order"] == "backward" and r["k"] in (0, r["n"])]
    if order == "random":
        per_seed = collections.defaultdict(list)
        for r in rows:
            if r["id"] == i and r["order"] == "random":
                per_seed[r["seed"]].append(r)
        ys = []
        for s, rs in per_seed.items():
            pts = sorted(base + rs, key=lambda r: r["frac"])
            ys.append(np.interp(grid, [r["frac"] for r in pts], [r[key] for r in pts]))
        return np.mean(ys, 0)
    pts = sorted([r for r in rows if r["id"] == i and r["order"] == order] +
                 ([] if order == "backward" else base), key=lambda r: r["frac"])
    return np.interp(grid, [r["frac"] for r in pts], [r[key] for r in pts])


fig, ax = plt.subplots(1, 3, figsize=(16, 4))
colors = {"backward": "#1f77b4", "forward": "#d62728", "random": "#7f7f7f"}
summary = {}
for o in ("backward", "forward", "random"):
    P = np.array([curve(i, o, "p_gold") for i in ids])
    K = np.array([curve(i, o, "kl_vs_full") for i in ids])
    m, se = P.mean(0), P.std(0, ddof=1) / np.sqrt(len(ids)) if len(ids) > 1 else 0 * P.mean(0)
    ax[0].plot(grid, m, label=o, color=colors[o]); ax[0].fill_between(grid, m - se, m + se, alpha=.15, color=colors[o])
    M = np.array([curve(i, o, "margin") for i in ids])
    ax[1].plot(grid, M.mean(0), label=o, color=colors[o])
    ax[2].plot(grid, K.mean(0), label=o, color=colors[o])
    summary[o] = (m, K.mean(0), M.mean(0))
nt = np.mean([r["p_gold"] for r in rows if r["order"] == "no_trace"])
ax[0].axhline(nt, ls="--", color="k", lw=1, label="no trace")
ax[0].set(xlabel="fraction of trace sentences revealed", ylabel="P(correct tool)",
          title=f"RQ2 unmasking, Qwen3-14B, {len(ids)} airline decision points")
ntm = np.mean([r["margin"] for r in rows if r["order"] == "no_trace"])
ax[1].axhline(ntm, ls="--", color="k", lw=1, label="no trace")
ax[1].set(xlabel="fraction of trace sentences revealed", ylabel="log-odds margin (gold vs best other)", title="Decision margin")
ax[2].set(xlabel="fraction of trace sentences revealed", ylabel="KL(full || masked)", title="Shift from full-trace distribution")
for a in ax: a.legend(frameon=False); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig(out, dpi=150)

print(f"points={len(ids)}  mean P(gold): no_trace={nt:.3f}")
print("frac    " + "".join(f"{g:7.2f}" for g in grid[::5]))
for o, (m, k, mg) in summary.items():
    print(f"P  {o:<8}" + "".join(f"{v:7.3f}" for v in m[::5]))
for o, (m, k, mg) in summary.items():
    print(f"M  {o:<8}" + "".join(f"{v:7.2f}" for v in mg[::5]))
print(f"no_trace margin={ntm:.2f}")
# AUC of recovery curve and sentences needed to reach 90% of full-trace P
print("\nper-point: margin full / filler / none | k90(margin) backward / forward (n)")
for i in ids:
    full = [r for r in rows if r["id"] == i and r["order"] == "backward" and r["k"] == r["n"]][0]
    fil = [r for r in rows if r["id"] == i and r["order"] == "backward" and r["k"] == 0][0]
    none = [r for r in rows if r["id"] == i and r["order"] == "no_trace"][0]
    def k90(o):
        rs = sorted([r for r in rows if r["id"] == i and r["order"] == o] + [full, fil], key=lambda r: r["k"])
        for r in rs:
            if r["margin"] >= 0.9 * full["margin"]:
                return r["k"]
    print(f"{i:<26}{full['margin']:7.2f} {fil['margin']:7.2f} {none['margin']:7.2f} | {k90('backward')} / {k90('forward')} ({full['n']})")
for o in ("backward", "forward", "random"):
    print(f"AUC margin {o:<8} {np.trapezoid(summary[o][2], grid):.2f}")
print("saved", out)
