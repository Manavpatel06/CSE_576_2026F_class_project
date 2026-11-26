"""Plot inspected aggregate five-context results; no inferred error bars."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]


def main():
    with (ROOT / "reports/rq3-v2-five-summary.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    models = ["Qwen3-14B", "Qwen3.6-27B"]
    expected = {("original", 1.), ("no_trace", 0.)} | {
        (m, r) for m in ("truncate", "truncate_end", "random") for r in (.25, .5)}
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), sharex=True, sharey=True)
    for col, model in enumerate(models):
        data = [r for r in rows if r["model"] == model]
        assert len(data) == 8 and {(r["method"], float(r["target_ratio"])) for r in data} == expected
        assert sum(int(r["observations"]) for r in data) == 80
        assert all(int(r["tasks"]) == 5 and int(r["snapshots"]) == 5 for r in data)
        for idx, field in enumerate(("p_gold", "top_tool_preserved")):
            ax = axes[idx, col]
            for method, label, color in [("truncate", "Keep beginning", "#2864b4"),
                                         ("truncate_end", "Keep end", "#d16b17"),
                                         ("random", "Random deletion", "#7c4ba5")]:
                points = sorted([r for r in data if r["method"] in (method, "original")],
                                key=lambda r: float(r["actual_ratio"]))
                ax.plot([float(r["actual_ratio"]) for r in points],
                        [float(r[field]) for r in points], "o-", color=color, label=label)
            no_trace = next(r for r in data if r["method"] == "no_trace")
            ax.scatter([0], [float(no_trace[field])], marker="X", s=65, color="#333333", label="No trace", zorder=5)
            ax.set_ylim(-.03, 1.05)
            ax.set_xlim(-.04, 1.04)
            ax.set_xticks([0, .25, .5, 1])
            ax.xaxis.set_major_formatter(PercentFormatter(1))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.grid(alpha=.2)
            if idx == 0:
                ax.set_title(model)
            else:
                ax.set_xlabel("Trace tokens retained")
            if col == 0:
                ax.set_ylabel("Mean gold-tool probability" if idx == 0 else "Original top tool preserved")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, bbox_to_anchor=(.5, .055))
    fig.suptitle("RQ3: corrected five-context comparison", fontsize=15)
    fig.text(.5, .025, "Five tasks, two gold tool types; random deletion averages five seeds per point.\n"
             "Phi: 0/5 eligible traces. Preservation can retain an incorrect decision. No error bars inferred.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .12, 1, .94))
    for ext in ("png", "svg"):
        fig.savefig(ROOT / f"reports/rq3_v2_five.{ext}", dpi=180)
    plt.close(fig)
    print("Verified 160 scored conditions in 16 aggregate rows; wrote PNG and SVG.")


if __name__ == "__main__":
    main()
