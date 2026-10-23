"""Summarize RQ4 scores into tables and two charts for the report.

Reads rq4/results/rq4_scores.csv and writes:
  rq4_summary.md       per-condition table, paired effects with 95% bootstrap CIs,
                       conflict outcomes, split by whether own reasoning was right
  rq4_conditions.png   mean P(ground-truth tool) per condition
  rq4_conflict.png     who wins when reasoning and helper disagree
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from common import CONDITIONS, RESULTS_DIR  # noqa: E402

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"

PAIRS = [
    ("Own reasoning", "ctx+R", "ctx"),
    ("Helper alone", "ctx+H", "ctx"),
    ("Helper on top of reasoning", "ctx+H+R", "ctx+R"),
    ("Filler on top of reasoning (control)", "ctx+Fill+R", "ctx+R"),
    ("Helper vs length-matched filler", "ctx+H+R", "ctx+Fill+R"),
]


def boot_ci(x, n=5000, seed=0):
    x = np.asarray(x, dtype=float)
    if len(x) == 0:
        return (float("nan"),) * 3
    rng = np.random.default_rng(seed)
    means = rng.choice(x, size=(n, len(x)), replace=True).mean(1)
    return x.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5)


def conflict_outcomes(df):
    """Share of snapshots where the top tool follows the reasoning, the helper, or neither."""
    out = {}
    for cond, reasoning_tool, helper_tool in [
        ("ctx+Hwrong+R", "gt_tool", "wrong_tool"),
        ("ctx+H+RtoB", "wrong_tool", "gt_tool"),
    ]:
        d = df[df.condition == cond]
        if d.empty:
            continue
        r = (d.top_tool == d[reasoning_tool]).mean()
        h = (d.top_tool == d[helper_tool]).mean()
        out[cond] = {"follows reasoning": r, "follows helper": h, "other tool": max(0.0, 1 - r - h), "n": len(d)}
    return out


def condition_table(df):
    order = [c[0] for c in CONDITIONS]
    desc = {c[0]: c[3] for c in CONDITIONS}
    rows = []
    for c in order:
        d = df[df.condition == c]
        if d.empty:
            continue
        m, lo, hi = boot_ci(d.p_gt)
        rows.append({
            "condition": c, "what it tests": desc[c], "n": len(d),
            "mean P(gt)": m, "95% CI": f"[{lo:.2f}, {hi:.2f}]",
            "top-1 = gt": d.top_is_gt.mean(), "top-1 = B": d.top_is_wrong.mean(),
            "median s=logP(gt)-logP(B)": d.s_gt_minus_wrong.median(),
            "mean KL vs ctx": d.kl_vs_ctx.mean(),
        })
    return pd.DataFrame(rows)


def paired_table(df):
    wide = df.pivot(index="snapshot", columns="condition", values="p_gt")
    wide_s = df.pivot(index="snapshot", columns="condition", values="s_gt_minus_wrong")
    rows = []
    for label, a, b in PAIRS:
        if a not in wide or b not in wide:
            continue
        m, lo, hi = boot_ci(wide[a] - wide[b])
        rows.append({"effect": label, "comparison": f"{a} − {b}",
                     "mean ΔP(gt)": m, "95% CI": f"[{lo:+.2f}, {hi:+.2f}]",
                     "mean Δs": (wide_s[a] - wide_s[b]).mean()})
    return pd.DataFrame(rows)


def fmt(df):
    """Markdown table without needing the `tabulate` package."""
    if df.empty:
        return "_no rows_"

    def cell(v):
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        if isinstance(v, (float, np.floating)):
            return f"{v:.2f}"
        return str(v)

    head = "| " + " | ".join(df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, sep, *body])


def style(ax):
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_conditions(ct, path):
    ct = ct.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.45 * len(ct) + 1.4), facecolor=SURFACE)
    style(ax)
    lo = ct["95% CI"].str.extract(r"\[(.*), (.*)\]").astype(float)
    err = np.vstack([ct["mean P(gt)"] - lo[0], lo[1] - ct["mean P(gt)"]])
    y = np.arange(len(ct))
    ax.barh(y, ct["mean P(gt)"], height=0.55, color=BLUE, edgecolor=SURFACE, linewidth=2)
    ax.errorbar(ct["mean P(gt)"], y, xerr=err, fmt="none", ecolor=INK2, elinewidth=1, capsize=2)
    for yi, v, hi in zip(y, ct["mean P(gt)"], lo[1]):
        ax.text(max(v, hi) + 0.015, yi, f"{v:.2f}", va="center", color=INK, fontsize=9)
    ax.set_yticks(y, ct["condition"], color=INK)
    ax.set_xlim(0, 1.12)
    ax.set_xlabel("Mean P(ground-truth tool), 95% bootstrap CI", color=INK2)
    ax.set_title("Probability of the correct next tool by condition", color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def plot_conflict(co, path):
    if not co:
        return
    labels = {"ctx+Hwrong+R": "Helper says B,\nreasoning says A",
              "ctx+H+RtoB": "Helper says A,\nreasoning says B"}
    cats = [("follows reasoning", BLUE), ("follows helper", ORANGE), ("other tool", AQUA)]
    conds = [c for c in labels if c in co]
    fig, ax = plt.subplots(figsize=(8, 2.6), facecolor=SURFACE)
    style(ax)
    for i, c in enumerate(conds):
        left = 0
        for name, color in cats:
            v = co[c][name]
            ax.barh(i, v, left=left, height=0.5, color=color, edgecolor=SURFACE, linewidth=2,
                    label=name if i == 0 else None)
            if v >= 0.08:
                ax.text(left + v / 2, i, f"{v:.0%}", ha="center", va="center", color="white", fontsize=9)
            left += v
    ax.set_yticks(range(len(conds)), [labels[c] for c in conds], color=INK)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title("When reasoning and helper disagree, which tool does the model pick?",
                 color=INK, loc="left")
    ax.legend(ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.18), labelcolor=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(RESULTS_DIR))
    args = ap.parse_args()
    res = Path(args.results)
    df = pd.read_csv(res / "rq4_scores.csv")

    ct, pt, co = condition_table(df), paired_table(df), conflict_outcomes(df)
    snaps = df.snapshot.nunique()
    own = df[df.condition == "ctx+R"].own_reasoning_correct.mean()
    lines = [
        "# RQ4 results: own reasoning vs. injected helper context",
        "",
        f"Snapshots: {snaps} (tasks: {df.task_id.nunique()}). "
        f"Own reasoning picks the ground-truth tool at {own:.0%} of snapshots. "
        f"Truncated reasoning traces: {int(df[df.condition == 'ctx'].truncated.sum())}.",
        "",
        "P(tool) is normalized over the 14 airline tools (tool name only). "
        "B is the most likely wrong tool under ctx+R. s = log P(gt) − log P(B).",
        "",
        "## Per condition",
        "",
        fmt(ct),
        "",
        "## Paired effects (same snapshots)",
        "",
        fmt(pt),
        "",
        "## Conflict outcomes",
        "",
        fmt(pd.DataFrame([{"condition": c, **v} for c, v in co.items()])),
        "",
    ]
    for flag, name in [(True, "own reasoning correct"), (False, "own reasoning wrong")]:
        ids = df[(df.condition == "ctx+R") & (df.own_reasoning_correct == flag)].snapshot
        sub = df[df.snapshot.isin(ids)]
        lines += [f"## Subset: {name} (n={len(ids)})", "", fmt(condition_table(sub)), ""]
    (res / "rq4_summary.md").write_text("\n".join(lines))
    plot_conditions(ct, res / "rq4_conditions.png")
    plot_conflict(co, res / "rq4_conflict.png")
    print("\n".join(lines[:20]))
    print(f"\nWrote {res / 'rq4_summary.md'}, rq4_conditions.png, rq4_conflict.png")


if __name__ == "__main__":
    main()
