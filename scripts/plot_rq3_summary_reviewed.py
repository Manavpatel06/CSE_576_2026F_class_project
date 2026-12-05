"""Plot user-supplied CPU aggregates on the post-hoc reviewed four-point subset."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]

def main():
    with (ROOT / "reports/rq3-summary-reviewed-four.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 9 and sum(int(r["observations"]) for r in rows) == 68
    assert all(int(r["tasks"]) == 4 and int(r["snapshots"]) == 4 for r in rows)
    fig, axes = plt.subplots(1, 2, figsize=(10, 5))
    for ax, field, title in zip(axes, ("p_gold", "top_tool_preserved"),
                               ("Mean gold-tool probability", "Original top tool preserved")):
        for method, label, color in [("summary", "Summary", "#167b60"),
                ("truncate_matched_summary", "Keep beginning", "#2864b4"),
                ("truncate_end_matched_summary", "Keep end", "#d16b17"),
                ("random_matched_summary", "Random deletion", "#7c4ba5")]:
            data = sorted((r for r in rows if r["method"] in (method, "original")),
                          key=lambda r: float(r["actual_ratio"]))
            ax.plot([float(r["actual_ratio"]) for r in data],
                    [float(r[field]) for r in data], "o-", label=label, color=color)
        ax.set(xlim=(.15, 1.03), ylim=(-.02, 1.05), title=title,
               xlabel="Mean trace tokens retained")
        ax.set_xticks([.21745020693551517, .39014851293994757, 1])
        ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=1))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(alpha=.2)
    fig.suptitle("Qwen3-14B: exploratory summary comparison", fontsize=15)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4,
               bbox_to_anchor=(.5, .10))
    fig.text(.5, .025, "Four contexts after post-hoc exclusion of t43_a1; qualitative next-decision review only.\n"
             "Controls match each summary's actual length. Random values average five seeds per context.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .20, 1, .94))
    for ext in ("png", "svg"):
        fig.savefig(ROOT / f"reports/rq3_summary_reviewed_four.{ext}", dpi=180)
    plt.close(fig)
    print("Verified 68 conditions across four contexts; wrote PNG and SVG.")

if __name__ == "__main__":
    main()
