"""Compare helper-before-reasoning (main run) with helper-after-reasoning (run_swap.py).

For every model with both rq4_scores.csv and rq4_swap_scores.csv, writes:
  results/<model>/rq4_swap_summary.md   effects in both orders, paired difference, conflicts
  results/models/swap_order.md          the same, all models side by side
  results/models/swap_order.png         helper effects in both orders, per model

Effects are measured against the same reference in both orders (ctx+R, or ctx+RtoB for the
redirected reasoning), so "after - before" is the pure effect of moving the helper.

  python analyze_swap.py
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from analyze import boot_ci, fmt  # noqa: E402
from common import RESULTS_DIR  # noqa: E402
from compare_models import find_runs  # noqa: E402

# (effect, helper before the reasoning, helper after the reasoning, reference without helper)
EFFECTS = [
    ("Correct helper", "ctx+H+R", "ctx+R+H", "ctx+R"),
    ("Wrong helper", "ctx+Hwrong+R", "ctx+R+Hwrong", "ctx+R"),
    ("Correct helper, reasoning redirected to B", "ctx+H+RtoB", "ctx+RtoB+H", "ctx+RtoB"),
    ("Neutral filler (control)", "ctx+Fill+R", "ctx+R+Fill", "ctx+R"),
]

# True conflicts only, as in analyze.py: (scenario, before, after, own reasoning correct?, who "wins" column)
CONFLICTS = [
    ("Wrong helper vs. correct own reasoning: reasoning wins", "ctx+Hwrong+R", "ctx+R+Hwrong", True, "gt_tool"),
    ("Correct helper vs. wrong own reasoning: helper rescues", "ctx+H+R", "ctx+R+H", False, "gt_tool"),
    ("Correct helper vs. redirected reasoning: helper wins", "ctx+H+RtoB", "ctx+RtoB+H", True, "gt_tool"),
]

INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"
BEFORE, AFTER = "#9a9893", "#257de0"


def ci_text(m, lo, hi):
    if np.isnan(m):
        return "n/a"
    v = lambda x: "0.00" if abs(x) < 0.005 else f"{x:+.2f}"  # noqa: E731  (no "-0.00")
    return f"{v(m)} [{v(lo)}, {v(hi)}]"


def effects(df: pd.DataFrame) -> list:
    wide = df.pivot(index="snapshot", columns="condition", values="p_gt")
    rows = []
    for name, before, after, ref in EFFECTS:
        if not {before, after, ref} <= set(wide.columns):
            continue
        w = wide[[before, after, ref]].dropna()
        rows.append({"effect": name, "n": len(w),
                     "before": boot_ci(w[before] - w[ref]), "after": boot_ci(w[after] - w[ref]),
                     "after - before": boot_ci(w[after] - w[before])})
    return rows


def conflicts(df: pd.DataFrame) -> list:
    own = df[df.condition == "ctx+R"].set_index("snapshot").own_reasoning_correct.astype(str).str.lower() == "true"
    rows = []
    for name, before, after, correct, col in CONFLICTS:
        ids = own[own == correct].index
        row = {"scenario": name}
        for key, cond in (("before", before), ("after", after)):
            d = df[(df.condition == cond) & df.snapshot.isin(ids)]
            row[key] = f"{int((d.top_tool == d[col]).sum())}/{len(d)}" if len(d) else "n/a"
        rows.append(row)
    return rows


def load(d: Path):
    main = pd.read_csv(d / "rq4_scores.csv")
    swap_path = d / "rq4_swap_scores.csv"
    if not swap_path.exists():
        return None
    swap = pd.read_csv(swap_path)
    main = main[main.snapshot.isin(set(swap.snapshot))]  # only points scored in both orders
    main = main[~main.condition.isin(set(swap.condition))]  # re-scored in the order-test job: use those
    return pd.concat([main, swap], ignore_index=True)


def model_section(label: str, df: pd.DataFrame) -> str:
    eff = pd.DataFrame([{"effect": r["effect"], "n": r["n"],
                         "helper before reasoning (main run)": ci_text(*r["before"]),
                         "helper after reasoning (order test)": ci_text(*r["after"]),
                         "after - before": ci_text(*r["after - before"])} for r in effects(df)])
    con = pd.DataFrame(conflicts(df)).rename(columns={"before": "helper before reasoning",
                                                       "after": "helper after reasoning"})
    return "\n\n".join([
        f"## {label}",
        "Change in P(correct tool) caused by the helper, mean [95% bootstrap CI], "
        "measured against the same condition without the helper:",
        fmt(eff),
        "True conflicts (count of points):",
        fmt(con),
    ])


def plot(results: dict, path: Path):
    names = ["Correct helper", "Wrong helper"]
    labels = list(results)
    rows = [(lab, n) for lab in labels for n in names]
    fig, ax = plt.subplots(figsize=(8.6, 0.55 * len(rows) + 1.8), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axvline(0, color=INK2, linewidth=1)
    ext = 0.3
    for i, (lab, n) in enumerate(rows):
        r = next((e for e in results[lab] if e["effect"] == n), None)
        if r is None:
            continue
        y = len(rows) - 1 - i
        for key, color, dy, mk in (("before", BEFORE, 0.14, "o"), ("after", AFTER, -0.14, "s")):
            m, lo, hi = r[key]
            ext = max(ext, abs(lo), abs(hi))
            ax.plot([lo, hi], [y + dy] * 2, color=color, linewidth=2, solid_capstyle="round")
            ax.plot(m, y + dy, mk, color=color, markersize=7, markeredgecolor=SURFACE, markeredgewidth=1.5,
                    label=("helper before reasoning (main run)" if key == "before" else
                           "helper after reasoning (order test)") if i == 0 else None)
            ax.text(max(hi, 0) + 0.02, y + dy, "0.00" if abs(m) < 0.005 else f"{m:+.2f}",
                    va="center", color=INK, fontsize=8)
    ax.set_yticks(range(len(rows)), [f"{lab}: {n.lower()}" for lab, n in rows][::-1], color=INK)
    lim = min(1.05, ext + 0.15)
    ax.set_xlim(-lim, lim)
    ax.set_xlabel("Change in P(correct tool) from adding the helper, mean with 95% bootstrap CI", color=INK2)
    ax.set_title("Does the helper matter more when it comes after the reasoning?", color=INK, loc="left", pad=30)
    ax.legend(ncol=2, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), labelcolor=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=str(RESULTS_DIR))
    ap.add_argument("--out", default=None, help="default: <results-root>/models")
    args = ap.parse_args()
    root = Path(args.results_root)
    out = Path(args.out or root / "models")
    out.mkdir(parents=True, exist_ok=True)

    sections, results = [], {}
    for _model, label, d, _snaps in find_runs(root):
        df = load(d)
        if df is None:
            print(f"{label}: no rq4_swap_scores.csv yet, skipped")
            continue
        sec = model_section(label, df)
        (d / "rq4_swap_summary.md").write_text(f"# RQ4 order test: {label}\n\n" + sec.split("\n\n", 1)[1] + "\n")
        sections.append(sec)
        results[label] = effects(df)
        print(f"{label}: {df[df.condition == 'ctx+R+H'].snapshot.nunique()} points -> {d / 'rq4_swap_summary.md'}")
    if not sections:
        raise SystemExit("no model has rq4_swap_scores.csv yet (run run_swap.py first)")

    head = ("# RQ4 order test: helper before vs. after the model's own reasoning\n\n"
            "Main run: the helper is in the user turn, so it comes before the reasoning. Order test "
            "(run_swap.py): the same helper block sits right after the reasoning, just before the tool "
            "call. Same decision points, reasoning R, wrong tool B and blocks in both orders.\n")
    (out / "swap_order.md").write_text(head + "\n" + "\n\n".join(sections) + "\n")
    plot(results, out / "swap_order.png")
    print(f"Wrote {out / 'swap_order.md'} and {out / 'swap_order.png'}")


if __name__ == "__main__":
    main()
