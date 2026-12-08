"""Draw the two-panel prefix figure used in the report (CPU only).

Reads prefix_scores.jsonl and scores.jsonl, excludes truncated traces (as prefix_traces.py does),
and plots, for f = 0 (context only), 0.25, 0.5, 0.75 and 1 (full trace):
  A. share of traces whose top tool already equals their full-trace top tool,
     for points where the traces agree vs. split;
  B. mean P(gold) for traces whose full trace ends on the gold tool vs. another tool.

  python make_prefix_figure.py            # writes analysis_prefix/fig_prefix_two_panel.png
"""
import argparse
from pathlib import Path

from analyze_prefix import build, curve, split_points
from score_traces import load_jsonl

HERE = Path(__file__).resolve().parent
FRACS = [0.0, 0.25, 0.5, 0.75, 1.0]


def panel_values(prefix_rows, score_rows):
    recs, _, _, _ = build(prefix_rows, score_rows)
    split = split_points(recs)
    groups = {
        "agree": [r for r in recs if r["id"] not in split],
        "split": [r for r in recs if r["id"] in split],
        "gold": [r for r in recs if r["final_gold"]],
        "off": [r for r in recs if not r["final_gold"]],
    }
    vals = {}
    for name, rows in groups.items():
        c = curve(rows, FRACS)
        key = "settled" if name in ("agree", "split") else "p_gt"
        vals[name] = ([p[key] for p in c], len(rows))
    return vals


def draw(vals, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    x = [0, 25, 50, 75, 100]
    blue, orange, ink, grey = "#2F5F9E", "#C2571A", "#14213D", "#4A5568"
    plt.rcParams.update({"font.size": 13, "axes.edgecolor": grey, "axes.labelcolor": ink,
                         "xtick.color": grey, "ytick.color": grey})
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.6))
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xticks(x)
        ax.set_xticklabels(["0%\n(context only)", "25%", "50%", "75%", "100%"])
        ax.set_ylim(0, 1.05)
        ax.grid(axis="y", alpha=.25)
        ax.set_xlabel("share of the reasoning trace kept")

    def line(ax, key, color, label, fmt, dy):
        ys, n = vals[key]
        ax.plot(x, ys, "-o", color=color, lw=2.5, label=f"{label} (n={n})")
        for xi, yi in zip(x, ys):
            ax.annotate(format(yi, fmt), (xi, yi), textcoords="offset points", xytext=(0, dy),
                        ha="center", color=color, fontsize=11)

    line(a, "agree", blue, "points where traces agree", ".0%", 8)
    line(a, "split", orange, "points where traces split", ".0%", -16)
    a.set_ylabel("traces already at their final tool")
    a.set_title("A. When does a trace commit to its tool?", loc="left", color=ink, fontsize=14)
    a.legend(frameon=False, loc="lower right", fontsize=11)

    line(b, "gold", blue, "trace ends on the gold tool", ".2f", 8)
    line(b, "off", orange, "trace ends on a wrong tool", ".2f", 8)
    b.set_ylabel("mean P(gold tool)")
    b.set_title("B. Wrong traces turn away from gold early", loc="left", color=ink, fontsize=14)
    b.legend(frameon=False, loc="center right", fontsize=11)

    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix-scores", default=str(HERE / "prefix_scores.jsonl"))
    ap.add_argument("--scores", default=str(HERE / "scores.jsonl"))
    ap.add_argument("--out", default=str(HERE / "analysis_prefix" / "fig_prefix_two_panel.png"))
    args = ap.parse_args(argv)
    vals = panel_values(load_jsonl(args.prefix_scores), load_jsonl(args.scores))
    for k, (ys, n) in vals.items():
        print(f"{k:6s} n={n:3d} " + " ".join(f"{y:.3f}" for y in ys))
    draw(vals, Path(args.out))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
