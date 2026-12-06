"""Two plain-language charts for the RQ4 part of the final video / report.

  results/models/rq4_example_t14_a1.png   one decision point: one sentence of the thinking flips the choice
  results/models/rq4_order_test.png       the helper matters more when it comes after the thinking

All numbers are read from the result files (rq4_scores.csv, rq4_swap_scores.csv).

  python make_video_charts.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from analyze_swap import effects, load  # noqa: E402
from common import RESULTS_DIR  # noqa: E402
from compare_models import find_runs  # noqa: E402

INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"
BEFORE, AFTER = "#77756f", "#257de0"  # neutral grey = baseline order, blue = order test

# (condition, plain-language label), in the order the story is told
STORY = [
    ("ctx", "Conversation only"),
    ("ctx+Hwrong", "+ wrong helper note"),
    ("ctx+Hwrong+R", "+ wrong helper note + the agent's own thinking"),
    ("ctx+RtoB", "+ the agent's thinking, last sentence changed"),
    ("ctx+H+RtoB", "+ correct helper note + that changed last sentence"),
]


def style(ax):
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0, labelsize=12)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def example_chart(scores: Path, snapshot: str, out: Path):
    df = pd.read_csv(scores)
    d = df[df.snapshot == snapshot].set_index("condition")
    gt = d.gt_tool.iloc[0]
    vals = [float(d.loc[c, "p_gt"]) for c, _ in STORY]
    fig, ax = plt.subplots(figsize=(12, 5.6), facecolor=SURFACE)
    style(ax)
    ys = list(range(len(STORY)))[::-1]
    ax.barh(ys, vals, height=0.56, color=AFTER)
    for y, v in zip(ys, vals):
        ax.text(max(v, 0) + 0.015, y, f"{v:.2f}", va="center", ha="left", fontsize=14, color=INK, weight="bold")
    ax.set_yticks(ys, [lab for _, lab in STORY], fontsize=13, color=INK)
    ax.set_xlim(0, 1.12)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xlabel(f"Model's confidence in the correct action ({gt}), 0 to 1", fontsize=12, color=INK2)
    fig.suptitle("Changing one sentence of the agent's thinking flips its choice",
                 x=0.02, y=0.975, ha="left", fontsize=18, color=INK, weight="bold")
    fig.text(0.02, 0.895, f"Qwen3-14B at one real airline decision point ({snapshot}): "
             "the customer has just confirmed a new booking", ha="left", fontsize=12.5, color=INK2)
    fig.tight_layout(rect=(0, 0, 1, 0.87))
    fig.savefig(out, dpi=170, facecolor=SURFACE)
    plt.close(fig)


def order_chart(root: Path, out: Path):
    rows = []
    for _model, label, d, _s in find_runs(root):
        df = load(d)
        if df is None:
            continue
        for e in effects(df):
            if e["effect"] in ("Correct helper", "Wrong helper"):
                rows.append((label, e["effect"], e["before"], e["after"]))
    groups = [(lab, eff) for lab, eff, _, _ in rows]
    fig, ax = plt.subplots(figsize=(12, 1.25 * len(groups) + 1.9), facecolor=SURFACE)
    style(ax)
    h = 0.34
    for i, (lab, eff, before, after) in enumerate(rows):
        y = len(rows) - 1 - i
        for (m, lo, hi), dy, color, name in ((before, h / 2, BEFORE, "Helper note before the thinking (main run)"),
                                             (after, -h / 2, AFTER, "Helper note after the thinking (order test)")):
            ax.barh(y + dy, m, height=h, color=color, label=name if i == 0 else None)
            ax.errorbar(m, y + dy, xerr=[[m - lo], [hi - m]], fmt="none", ecolor=INK2, elinewidth=1,
                        capsize=4, alpha=0.8)
            edge = hi if m >= 0 else lo
            ax.text(edge + (0.012 if m >= 0 else -0.012), y + dy, "0.00" if abs(m) < 0.005 else f"{m:+.2f}",
                    va="center", ha="left" if m >= 0 else "right", fontsize=13, color=INK, weight="bold")
    ax.axvline(0, color=INK2, linewidth=1.2)
    ax.set_yticks(range(len(rows))[::-1],
                  [f"{lab}\n{'correct' if eff == 'Correct helper' else 'wrong'} helper note" for lab, eff in groups],
                  fontsize=13, color=INK)
    ext = max(max(abs(b[1]), abs(b[2]), abs(a[1]), abs(a[2])) for _, _, b, a in rows) + 0.1
    ax.set_xlim(-ext, ext)
    ax.set_xlabel("Change in the model's confidence in the correct action caused by the helper note "
                  "(bar = mean of 30 decision points, line = 95% interval)", fontsize=11.5, color=INK2)
    fig.suptitle("When the helper note comes after the thinking, the agent follows it more",
                 x=0.02, ha="left", fontsize=18, color=INK, weight="bold")
    ax.legend(ncol=2, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=12, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(out, dpi=170, facecolor=SURFACE)
    plt.close(fig)


def main():
    out = RESULTS_DIR / "models"
    out.mkdir(parents=True, exist_ok=True)
    example_chart(RESULTS_DIR / "rq4_scores.csv", "t14_a1", out / "rq4_example_t14_a1.png")
    order_chart(RESULTS_DIR, out / "rq4_order_test.png")
    print(f"Wrote {out / 'rq4_example_t14_a1.png'} and {out / 'rq4_order_test.png'}")


if __name__ == "__main__":
    main()
