"""Plot observed cache/full-forward parity errors from the two Sol pilots."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import LogFormatterMathtext

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def sci(value):
    mantissa, exponent = f"{value:.2e}".split("e")
    return rf"$\mathdefault{{{mantissa}}}\times10^{{{int(exponent)}}}$"


def main():
    bf16 = json.loads((REPORTS / "rq3-cached-parity-failure.json").read_text(encoding="utf-8"))
    fp32 = json.loads((REPORTS / "rq3-fp32-pilot-evidence.json").read_text(encoding="utf-8"))
    a = {r["condition"]: r for r in bf16["comparisons"]}
    b = {r["condition"]: r for r in fp32["comparisons"]}
    order = ["original", "no_trace", "half_beginning", "half_end_padded"]
    labels = ["Original trace", "No trace", "Half: beginning", "Half: end + padding"]
    tolerance = bf16["probability_atol"]
    assert tolerance == fp32["probability_atol"] == 1e-4
    assert set(a) == set(b) == set(order)
    assert sum(r["passed"] for r in a.values()) == 3
    assert sum(r["passed"] for r in b.values()) == 4

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none"})
    amber, teal = "#B7791F", "#087E8B"
    ink, muted = "#152536", "#536475"
    fig = plt.figure(figsize=(12.8, 7.2), facecolor="white")
    ax = fig.add_axes([.105, .265, .865, .49])
    ax.set_facecolor("white")
    fig.text(.055, .945, "FP32/math passed all four scorer-agreement checks",
             fontsize=20, fontweight="bold", color=ink, va="top")
    fig.text(.055, .887,
             "One shared airline snapshot  |  Cached vs full-forward probabilities  |  Lower error is better",
             fontsize=11.4, color=muted, va="top")
    fig.legend(handles=[Patch(facecolor=amber, label="BF16 / default attention"),
                        Patch(facecolor=teal, label="FP32 / math attention")],
               loc="upper left", bbox_to_anchor=(.095, .85), ncol=2,
               frameon=False, fontsize=11, handlelength=1.4, columnspacing=2.5)

    width = .29
    xa = [i - width / 2 - .025 for i in range(4)]
    xb = [i + width / 2 + .025 for i in range(4)]
    va = [a[k]["max_probability_error"] for k in order]
    vb = [b[k]["max_probability_error"] for k in order]
    ax.set_yscale("log")
    ax.set_ylim(1e-12, 1)
    ax.set_xlim(-.6, 3.6)
    ax.axhspan(tolerance, 1, color="#FFF2F0", zorder=0)
    ax.bar(xa, va, width=width, color=amber, zorder=3)
    ax.bar(xb, vb, width=width, color=teal, zorder=3)
    ax.axhline(tolerance, color="#9B2C2C", lw=1.5, ls=(0, (5, 4)), zorder=4)
    ax.text(3.53, tolerance * 1.55, "Tolerance = 0.0001", ha="right",
            color="#9B2C2C", fontsize=10, bbox=dict(facecolor="white", edgecolor="none", pad=2))
    for i, (x, v) in enumerate(zip(xa, va)):
        failed = v > tolerance
        label = sci(v) + ("\nFAIL" if failed else "")
        ax.text(x, v * (1.45 if failed else 1.65), label, ha="center", va="bottom",
                color="#9B2C2C" if failed else ink, fontsize=9.2,
                fontweight="bold" if failed else "normal")
    for x, v in zip(xb, vb):
        ax.text(x, v * 1.65, sci(v), ha="center", va="bottom", color=teal, fontsize=9.2)

    ax.set_xticks(range(4), labels, fontsize=11)
    ax.tick_params(axis="x", length=0, pad=12)
    ax.set_yticks([10.0 ** n for n in range(-12, 1, 2)])
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_ylabel("Maximum absolute probability difference\n(logarithmic scale)", fontsize=11, labelpad=12)
    ax.grid(axis="y", which="major", color="#DCE3E9", lw=.7, zorder=0)
    ax.spines["left"].set_color("#BAC5CF")
    ax.spines["bottom"].set_color("#BAC5CF")
    fig.text(.11, .155, "BF16 / default:  3 of 4 pass", fontsize=12, fontweight="bold",
             color=amber, bbox=dict(boxstyle="round,pad=.5", facecolor="#FBF4E8", edgecolor="none"))
    fig.text(.52, .155, "FP32 / math:  4 of 4 pass", fontsize=12, fontweight="bold",
             color=teal, bbox=dict(boxstyle="round,pad=.5", facecolor="#EAF5F4", edgecolor="none"))
    fig.text(.055, .083,
             "Both precision and attention backend changed. This comparison does not isolate the cause of the earlier mismatch.",
             fontsize=9.6, color=muted)
    fig.text(.055, .048,
             "Scoring validation only; not evidence of compression effectiveness. Top tool agreed in all eight comparisons.",
             fontsize=9.6, color=muted)
    fig.text(.055, .015, "Source: supplied Sol logs, jobs 67032161 and 67037146. Qwen3-14B; same input snapshot and model revision.",
             fontsize=8.5, color=muted)
    for suffix in ("png", "svg"):
        path = REPORTS / f"rq3_precision_parity.{suffix}"
        fig.savefig(path, dpi=250, facecolor="white")
        if suffix == "svg":
            path.write_text("\n".join(line.rstrip() for line in path.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8")
        print(path)
    plt.close(fig)


if __name__ == "__main__":
    main()
