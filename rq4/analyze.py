"""Summarize RQ4 scores into tables and two charts for the report.

Reads rq4/results/rq4_scores.csv and writes:
  rq4_summary.md       per-condition table, paired effects with 95% bootstrap CIs,
                       conflict outcomes, split by whether own reasoning was right
  rq4_conditions.png   mean P(ground-truth tool) per condition
  rq4_conflict.png     who wins when reasoning and helper disagree
"""

import argparse
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from common import (  # noqa: E402
    CONDITIONS, FOLLOWUP_CONDITIONS, REPLAY_PATH, RESULTS_DIR, SNAPSHOTS_PATH, model_paths, preset,
)

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"

PAIRS = [
    ("Own reasoning", "ctx+R", "ctx"),
    ("Helper alone", "ctx+H", "ctx"),
    ("Wrong helper alone", "ctx+Hwrong", "ctx"),
    ("Helper on top of reasoning", "ctx+H+R", "ctx+R"),
    ("Redirecting the reasoning's conclusion", "ctx+RtoB", "ctx+R"),
    ("Filler on top of reasoning (control)", "ctx+Fill+R", "ctx+R"),
    ("Helper vs length-matched filler", "ctx+H+R", "ctx+Fill+R"),
]

FOLLOWUP_PAIRS = [
    ("Helper seen while thinking vs. added afterwards", "ctx+H+R_H", "ctx+H+R"),
    ("Helper seen while thinking vs. no helper", "ctx+H+R_H", "ctx+R2"),
    ("Reasoning written with helper (helper then removed) vs. no helper", "ctx+R_H", "ctx+R2"),
    ("Wrong helper seen while thinking vs. no helper", "ctx+Hwrong+R_Hw", "ctx+R2"),
    ("Fresh resample vs. original reasoning (sampling noise)", "ctx+R2", "ctx+R"),
]


def boot_ci(x, n=5000, seed=0):
    x = np.asarray(x, dtype=float)
    if len(x) == 0:
        return (float("nan"),) * 3
    rng = np.random.default_rng(seed)
    means = rng.choice(x, size=(n, len(x)), replace=True).mean(1)
    return x.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5)


# True conflicts only. B is the reasoning's own favourite wrong tool, so a "wrong" helper
# suggesting B *agrees* with reasoning that was already wrong. Each scenario is therefore
# restricted to the snapshots where reasoning and helper really point at different tools.
# (label, condition, subset by own reasoning correct?, tool the reasoning points to,
#  tool the helper points to, same condition without the helper)
CONFLICTS = [
    ("Wrong helper vs. correct own reasoning", "ctx+Hwrong+R", True, "gt_tool", "wrong_tool", "ctx+R"),
    ("Correct helper vs. wrong own reasoning", "ctx+H+R", False, "wrong_tool", "gt_tool", "ctx+R"),
    ("Correct helper vs. redirected reasoning", "ctx+H+RtoB", True, "wrong_tool", "gt_tool", "ctx+RtoB"),
]


def conflict_outcomes(df):
    """Who wins when reasoning and helper point at different tools."""
    own = df[df.condition == "ctx+R"].set_index("snapshot").own_reasoning_correct
    rows = []
    for label, cond, correct, r_col, h_col, no_helper in CONFLICTS:
        ids = own[own == correct].index
        d = df[(df.condition == cond) & df.snapshot.isin(ids)]
        b = df[(df.condition == no_helper) & df.snapshot.isin(ids)]
        if d.empty:
            continue
        r = (d.top_tool == d[r_col]).mean()
        h = (d.top_tool == d[h_col]).mean()
        rows.append({
            "scenario": label, "condition": cond, "n": len(d),
            "follows reasoning": r, "follows helper": h, "other tool": max(0.0, 1 - r - h),
            "follows reasoning, no helper": (b.top_tool == b[r_col]).mean() if not b.empty else float("nan"),
        })
    return pd.DataFrame(rows)


REPLY_RE = re.compile(
    r"\b(should|need to|will|let me|I'll|I will|must|better to)\s+(first\s+)?"
    r"(ask|respond|reply|send (a|the) message|inform|clarify|confirm with|wait for)",
    re.IGNORECASE,
)


def error_breakdown(df, snapshots_path, replay_path):
    """Why own reasoning picked the 'wrong' tool: wanted to message the user, wanted a lookup first, or other."""
    try:
        snaps = {json.loads(line)["id"]: json.loads(line) for line in open(snapshots_path) if line.strip()}
        types = json.loads(Path(replay_path).read_text())["tool_types"]
    except (FileNotFoundError, KeyError):
        return pd.DataFrame()
    r = df[(df.condition == "ctx+R") & (~df.own_reasoning_correct)]
    rows = []
    for _, x in r.iterrows():
        tail = snaps.get(x.snapshot, {}).get("reasoning", "")[-500:]
        if REPLY_RE.search(tail):
            why = "reasoning wants to message the user (no tool yet)"
        elif types.get(x.top_tool) == "READ":
            why = "reasoning wants to look something up first"
        else:
            why = "reasoning picks a different action"
        rows.append({"snapshot": x.snapshot, "ground truth": x.gt_tool, "model picks": x.top_tool, "why": why})
    return pd.DataFrame(rows)


def condition_table(df, conds=CONDITIONS):
    order = [c[0] for c in conds]
    desc = {c[0]: c[3] for c in conds}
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


def paired_table(df, pairs=PAIRS):
    wide = df.pivot(index="snapshot", columns="condition", values="p_gt")
    wide_s = df.pivot(index="snapshot", columns="condition", values="s_gt_minus_wrong")
    rows = []
    for label, a, b in pairs:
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


def plot_conditions(ct, path, title="Probability of the correct next tool by condition"):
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
    ax.set_title(title, color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def plot_conflict(co, path):
    if co.empty:
        return
    cats = [("follows reasoning", BLUE), ("follows helper", ORANGE), ("other tool", AQUA)]
    co = co.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8, 0.75 * len(co) + 1.5), facecolor=SURFACE)
    style(ax)
    for i, row in co.iterrows():
        left = 0
        for name, color in cats:
            v = row[name]
            ax.barh(i, v, left=left, height=0.5, color=color, edgecolor=SURFACE, linewidth=2,
                    label=name if i == 0 else None)
            if v >= 0.08:
                ax.text(left + v / 2, i, f"{v:.0%}", ha="center", va="center", color="white", fontsize=9)
            left += v
        nh = row["follows reasoning, no helper"]
        if not np.isnan(nh):  # where "follows reasoning" lands when the helper is absent
            ax.plot([nh, nh], [i - 0.36, i + 0.36], color=INK, linewidth=2,
                    label="follows reasoning without helper" if i == 0 else None)
    labels = [s.replace(" vs. ", " vs.\n") + f" (n={n})" for s, n in zip(co.scenario, co.n)]
    ax.set_yticks(range(len(co)), labels, color=INK)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title("When reasoning and helper disagree, which wins?", color=INK, loc="left")
    ax.legend(ncol=2, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.16), labelcolor=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None, help="use this model's results folder and snapshots file")
    ap.add_argument("--results", default=None)
    ap.add_argument("--snapshots", default=None)
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    args = ap.parse_args()
    snap_default, res_default = model_paths(args.model) if args.model else (SNAPSHOTS_PATH, RESULTS_DIR)
    res = Path(args.results or res_default)
    args.snapshots = args.snapshots or str(snap_default)
    df = pd.read_csv(res / "rq4_scores.csv")
    label = preset(args.model)["label"] if args.model else "Qwen3-14B"
    if (res / "run_info.json").exists():
        label = json.loads((res / "run_info.json").read_text()).get("label", label)

    ct, pt, co = condition_table(df), paired_table(df), conflict_outcomes(df)
    eb = error_breakdown(df, args.snapshots, args.replay)
    snaps = df.snapshot.nunique()
    own = df[df.condition == "ctx+R"].own_reasoning_correct.mean()
    lines = [
        f"# RQ4 results ({label}): own reasoning vs. injected helper context",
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
        "## Conflict outcomes (true conflicts only)",
        "",
        "B is the reasoning's own favourite wrong tool, so each scenario keeps only the snapshots "
        "where reasoning and helper point at different tools. The last column is the same setup "
        "without the helper, for comparison.",
        "",
        fmt(co),
        "",
        "## Why own reasoning picked a 'wrong' tool",
        "",
        (fmt(eb.groupby("why").size().rename("n").reset_index()) + "\n\n" + fmt(eb)) if not eb.empty
        else "_snapshots file not found_",
        "",
    ]
    for flag, name in [(True, "own reasoning correct"), (False, "own reasoning wrong")]:
        ids = df[(df.condition == "ctx+R") & (df.own_reasoning_correct == flag)].snapshot
        sub = df[df.snapshot.isin(ids)]
        lines += [f"## Subset: {name} (n={len(ids)})", "", fmt(condition_table(sub)), ""]
    (res / "rq4_summary.md").write_text("\n".join(lines))
    plot_conditions(ct, res / "rq4_conditions.png",
                    title=f"{label}: probability of the correct next tool by condition")
    plot_conflict(co, res / "rq4_conflict.png")
    print(f"Wrote {res / 'rq4_summary.md'}, rq4_conditions.png, rq4_conflict.png")

    if (res / "rq4b_scores.csv").exists():
        followup(df, pd.read_csv(res / "rq4b_scores.csv"), res)


def followup(main_df, fdf, res):
    """Follow-up: reasoning generated while the helper is visible."""
    keep = ["ctx", "ctx+R", "ctx+H+R"]
    both = pd.concat([main_df[main_df.condition.isin(keep) & main_df.snapshot.isin(fdf.snapshot)], fdf])
    conds = [c for c in CONDITIONS if c[0] in keep] + FOLLOWUP_CONDITIONS
    ct, pt = condition_table(both, conds), paired_table(both, FOLLOWUP_PAIRS)
    own = main_df[main_df.condition == "ctx+R"].set_index("snapshot").own_reasoning_correct

    def rate(cond, correct, col):
        ids = own[own == correct].index
        d = both[(both.condition == cond) & both.snapshot.isin(ids)]
        return (d.top_tool == d[col]).mean(), len(d)

    rows = []
    for label, cond, correct, col in [
        ("Rescued: wrong own reasoning, correct helper seen while thinking → picks gt",
         "ctx+H+R_H", False, "gt_tool"),
        ("   same snapshots, fresh resample without helper → picks gt", "ctx+R2", False, "gt_tool"),
        ("Misled: correct own reasoning, wrong helper seen while thinking → picks B",
         "ctx+Hwrong+R_Hw", True, "wrong_tool"),
        ("   same snapshots, fresh resample without helper → picks B", "ctx+R2", True, "wrong_tool"),
    ]:
        v, n = rate(cond, correct, col)
        rows.append({"measure": label, "condition": cond, "n": n, "rate": v})
    lines = [
        "# RQ4 follow-up: does the helper act through the reasoning?",
        "",
        "In the main run the reasoning R was written without the helper and the helper was "
        "added afterwards. Here the model writes its reasoning while the helper is visible "
        "(R_H, or R_Hw for the wrong helper), as in deployed IRMA. R2 is a fresh resample with "
        "no helper, to separate the helper's effect from ordinary sampling variation.",
        "",
        "## Per condition",
        "",
        fmt(ct),
        "",
        "## Paired effects (same snapshots)",
        "",
        fmt(pt),
        "",
        "## Rescue and misleading rates",
        "",
        fmt(pd.DataFrame(rows)),
        "",
    ]
    (res / "rq4b_summary.md").write_text("\n".join(lines))
    plot_conditions(ct, res / "rq4b_followup.png",
                    title="Reasoning written with vs. without the helper visible")
    print(f"Wrote {res / 'rq4b_summary.md'}, rq4b_followup.png")


if __name__ == "__main__":
    main()
