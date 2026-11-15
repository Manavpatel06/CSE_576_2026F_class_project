"""Plot user-supplied Sol aggregate summaries; no model calls or invented errors."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]


def main():
    with (ROOT / "reports/rq3-family-pilot-summary.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    models = ["Qwen3-14B", "Qwen3.6-27B", "Phi-4-reasoning"]
    expected = {("original", 1.), ("no_trace", 0.)} | {
        (method, ratio) for method in ("random", "truncate", "truncate_end") for ratio in (.25, .5)}
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.3), sharex=True)
    colors = {"truncate": "#2864b4", "truncate_end": "#d16b17", "random": "#7c4ba5"}
    labels = {"truncate": "Keep beginning", "truncate_end": "Keep end", "random": "Random deletion (mean of 5)"}
    for col, model in enumerate(models):
        data = [r for r in rows if r["model"] == model]
        if len(data) != 8 or {(r["method"], float(r["target_ratio"])) for r in data} != expected:
            raise ValueError(f"Incomplete/duplicate summary for {model}")
        for r in data:
            if not all(0 <= float(r[k]) <= 1 for k in ("p_gold", "actual_ratio", "top_tool_preserved", "gold_tool_accuracy")):
                raise ValueError("Probability/fraction outside [0, 1]")
            if int(r["observations"]) != (5 if r["method"] == "random" else 1):
                raise ValueError("Unexpected replicate count")
        original = next(r for r in data if r["method"] == "original")
        none = next(r for r in data if r["method"] == "no_trace")
        for row_index, field in enumerate(("p_gold", "top_tool_preserved")):
            ax = axes[row_index, col]
            ax.axhline(float(original[field]), color="#333333", linestyle="--", linewidth=1, label="Full trace")
            ax.scatter([0], [float(none[field])], marker="X", color="#333333", s=65, label="No trace", zorder=4)
            for method in colors:
                subset = sorted([r for r in data if r["method"] == method], key=lambda r: float(r["actual_ratio"]))
                ax.plot([float(r["actual_ratio"]) for r in subset], [float(r[field]) for r in subset],
                        color=colors[method], marker="o", linewidth=2, label=labels[method])
            ax.set(xlim=(-.04, 1.04), ylim=(-.035, 1.035), xticks=[0,.25,.5,1])
            ax.xaxis.set_major_formatter(PercentFormatter(1))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.grid(alpha=.18)
            if row_index == 0:
                mode = "greedy, cap 1536" if col < 2 else "sampled diagnostic, cap 4096"
                ax.set_title(model + "\n" + mode, fontsize=11, fontweight="bold")
            else:
                ax.set_xlabel("Trace tokens retained")
            if col == 0:
                ax.set_ylabel("Gold-tool probability" if row_index == 0 else "Original top tool preserved")
    handles, labels_ = axes[0,0].get_legend_handles_labels()
    fig.legend(handles, labels_, loc="lower center", ncol=3, fontsize=9, bbox_to_anchor=(.5,.045))
    fig.suptitle("RQ3 pilot: preserving a decision does not establish correctness", fontsize=15, fontweight="bold", y=.98)
    fig.text(.5,.015,"One airline decision point per model; candidate-normalized probabilities. Different Phi decoding. No population estimates or seed error bars.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0,.12,1,.94))
    for ext in ("png", "svg"):
        fig.savefig(ROOT / f"reports/rq3_family_pilot.{ext}", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print("Validated 24 summary rows; wrote reports/rq3_family_pilot.png and .svg")


if __name__ == "__main__":
    main()
