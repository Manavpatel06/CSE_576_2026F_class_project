"""Every RQ4 number, table row and figure used in the final report, computed from the result files.

Writes to results/report/:
  rq4_numbers.json        every number cited in the report text (with n and 95% CI)
  tab_rq4_effects.tex     main table rows: effects per model, conflicts, own-reasoning accuracy
  tab_rq4_effects_phi.tex appendix rows: the same for Phi-4-reasoning
  tab_rq4_conditions.tex  appendix rows: mean P(gold) and Top-1 per condition, all four models
  tab_rq4_order.tex       appendix rows: order test, helper before vs. after the reasoning
  tab_rq4_example.tex     appendix rows: decision point t14_a1, every condition, all four models
  fig_rq4_order.pdf       main figure: order test (single ACL column)

Effects are paired differences over decision points, delta = P(gold | condition) - P(gold | reference),
mean with a 95% percentile bootstrap over points (analyze.boot_ci: 5,000 resamples, seed 0).

  python make_report_assets.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from analyze import boot_ci  # noqa: E402
from analyze_swap import conflicts as swap_conflicts  # noqa: E402
from analyze_swap import effects as swap_effects  # noqa: E402
from analyze_swap import load as swap_load  # noqa: E402
from common import RESULTS_DIR  # noqa: E402

OUT = RESULTS_DIR / "report"
MODELS = [  # (key, label in the paper, results folder); main-body models first
    ("qwen3_14b", "Qwen3-14B", RESULTS_DIR),
    ("qwen3.6_27b", "Qwen3.6-27B", RESULTS_DIR / "qwen3.6_27b"),
    ("gpt_oss_20b", "gpt-oss-20b", RESULTS_DIR / "gpt_oss_20b"),
    ("phi4_reasoning", "Phi-4-reasoning", RESULTS_DIR / "phi4_reasoning"),
]
MAIN = ["qwen3_14b", "qwen3.6_27b", "gpt_oss_20b"]

# (key, label, condition, reference)
EFFECTS = [
    ("own_reasoning", "Own reasoning $R$", "ctx+R", "ctx"),
    ("helper_alone", "Helper $H$, no reasoning", "ctx+H", "ctx"),
    ("wrong_helper_alone", "Wrong helper $H_B$, no reasoning", "ctx+Hwrong", "ctx"),
    ("helper_with_R", "$H$ added to $R$", "ctx+H+R", "ctx+R"),
    ("wrong_helper_with_R", "$H_B$ added to $R$", "ctx+Hwrong+R", "ctx+R"),
    ("filler_with_R", "Filler added to $R$ (control)", "ctx+Fill+R", "ctx+R"),
    ("last_sentence_to_B", "Last sentence of $R$ to $B$", "ctx+RtoB", "ctx+R"),
    ("helper_with_RtoB", "$H$ added to $R_{\\to B}$", "ctx+H+RtoB", "ctx+RtoB"),
]
# true conflicts, as in analyze.py: (key, label, condition, own reasoning correct?, winner column)
CONFLICTS = [
    ("reasoning_beats_wrong_helper", "$R$ correct, $H_B$: $R$ wins", "ctx+Hwrong+R", True, "gt_tool"),
    ("helper_rescues_wrong_R", "$R$ wrong, $H$: $H$ rescues", "ctx+H+R", False, "gt_tool"),
    ("helper_beats_RtoB", "$R_{\\to B}$, $H$: $H$ wins", "ctx+H+RtoB", True, "gt_tool"),
]
CONDITIONS = [
    ("ctx", "Context only"), ("ctx+R", "+ $R$"), ("ctx+H", "+ $H$"), ("ctx+H+R", "+ $H$ + $R$"),
    ("ctx+Fill+R", "+ filler + $R$"), ("ctx+Hwrong+R", "+ $H_B$ + $R$"), ("ctx+Hwrong", "+ $H_B$"),
    ("ctx+RtoB", "+ $R_{\\to B}$"), ("ctx+H+RtoB", "+ $H$ + $R_{\\to B}$"),
]
SWAP = [("helper", "Correct helper $H$"), ("wrong_helper", "Wrong helper $H_B$"),
        ("helper_vs_RtoB", "$H$ vs.\\ $R_{\\to B}$"), ("filler", "Filler (control)")]
SWAP_NAMES = {"Correct helper": "helper", "Wrong helper": "wrong_helper",
              "Correct helper, reasoning redirected to B": "helper_vs_RtoB", "Neutral filler (control)": "filler"}


def num(x, signed=True):
    if abs(x) < 0.005:
        return "0.00"
    return f"{x:+.2f}".replace("-", "$-$") if signed else f"{x:.2f}"


def ci(m, lo, hi):
    return f"{num(m)} [{num(lo)}, {num(hi)}]"


def model_numbers(d: Path) -> dict:
    df = pd.read_csv(d / "rq4_scores.csv")
    wide = df.pivot(index="snapshot", columns="condition", values="p_gt")
    top = df.pivot(index="snapshot", columns="condition", values="top_is_gt").astype(str).str.lower() == "true" \
        if False else df.assign(t=df.top_is_gt.astype(str).str.lower() == "true").pivot(
            index="snapshot", columns="condition", values="t")
    out = {"n_points": int(len(wide)), "n_tasks": int(df.task_id.nunique()),
           "mean_p_gold": {c: float(wide[c].mean()) for c in wide.columns},
           "top1": {c: float(top[c].mean()) for c in top.columns},
           "effects": {}, "conflicts": {}}
    for key, _, cond, ref in EFFECTS:
        m, lo, hi = boot_ci(wide[cond] - wide[ref])
        out["effects"][key] = {"cond": cond, "ref": ref, "mean": m, "lo": lo, "hi": hi, "n": int(len(wide))}
    own = df[df.condition == "ctx+R"].set_index("snapshot").own_reasoning_correct.astype(str).str.lower() == "true"
    out["own_reasoning_correct"] = int(own.sum())
    for key, _, cond, correct, col in CONFLICTS:
        ids = own[own == correct].index
        d2 = df[(df.condition == cond) & df.snapshot.isin(ids)]
        out["conflicts"][key] = {"k": int((d2.top_tool == d2[col]).sum()), "n": int(len(d2))}
    flips = df[(df.condition == "ctx+RtoB") & df.snapshot.isin(own[own].index)]
    out["last_sentence_flips_correct_R"] = {"k": int((flips.top_tool != flips.gt_tool).sum()), "n": int(len(flips))}
    return out


def swap_numbers(d: Path):
    df = swap_load(d)
    if df is None:
        return None
    eff = {SWAP_NAMES[e["effect"]]: {k: dict(zip(("mean", "lo", "hi"), e[k])) for k in ("before", "after", "after - before")}
           | {"n": e["n"]} for e in swap_effects(df)}
    con = {r["scenario"]: {"before": r["before"], "after": r["after"]} for r in swap_conflicts(df)}
    return {"effects": eff, "conflicts": con}


def example_rows(snapshot: str) -> dict:
    rows = {}
    for key, _, d in MODELS:
        df = pd.read_csv(d / "rq4_scores.csv")
        s = df[df.snapshot == snapshot].set_index("condition")
        rows[key] = {"p_gold": {c: float(s.loc[c, "p_gt"]) for c in s.index},
                     "gt_tool": s.gt_tool.iloc[0], "B": s.wrong_tool.iloc[0]}
    return rows


def order_figure(sw: dict, path: Path):
    plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
                         "mathtext.fontset": "stix", "font.size": 8, "pdf.fonttype": 42})
    names = [("helper", "Correct helper $H$"), ("wrong_helper", "Wrong helper $H_B$"),
             ("helper_vs_RtoB", "$H$ vs. $R_{\\to B}$"), ("filler", "Filler (control)")]
    panels = [(lab, sw[k]) for k, lab, _ in MODELS if sw.get(k)]
    fig, axes = plt.subplots(1, len(panels), figsize=(3.05, 1.9), sharey=True)
    for ax, (lab, s) in zip(axes, panels):
        for i, (k, _) in enumerate(names):
            y = len(names) - 1 - i
            for key, color, dy, mk in (("before", "#77756f", 0.14, "o"), ("after", "#257de0", -0.14, "s")):
                e = s["effects"][k][key]
                ax.plot([e["lo"], e["hi"]], [y + dy] * 2, color=color, lw=1.1)
                ax.plot(e["mean"], y + dy, mk, color=color, ms=3.6, mec="white", mew=0.5)
        ax.axvline(0, color="#52514e", lw=0.6)
        ax.set_title(lab, fontsize=8, pad=3)
        ax.set_xlim(-0.35, 0.55)
        ax.set_xticks([-0.25, 0, 0.25, 0.5])
        ax.tick_params(length=2, labelsize=7)
        ax.grid(axis="x", color="#e4e3df", lw=0.5)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_yticks(range(len(names))[::-1], [n for _, n in names])
    fig.text(0.6, 0.015, "Change in $P(\\mathrm{gold})$ from adding the block", ha="center", fontsize=7.5)
    h = [plt.Line2D([], [], color="#77756f", marker="o", ms=3.6, lw=1.1, label="helper before $R$"),
         plt.Line2D([], [], color="#257de0", marker="s", ms=3.6, lw=1.1, label="helper after $R$")]
    fig.legend(handles=h, ncol=2, loc="upper center", bbox_to_anchor=(0.6, 1.02), frameon=False, fontsize=7)
    fig.tight_layout(rect=(0, 0.07, 1, 0.92), w_pad=0.6)
    fig.savefig(path)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    nums = {"bootstrap": "percentile, 5000 resamples over decision points, seed 0", "models": {}}
    for key, label, d in MODELS:
        nums["models"][key] = model_numbers(d) | {"label": label, "order_test": swap_numbers(d)}
    nums["example_t14_a1"] = example_rows("t14_a1")
    nums["example_t27_a0"] = example_rows("t27_a0")
    (OUT / "rq4_numbers.json").write_text(json.dumps(nums, indent=1))
    M = nums["models"]

    lines = []
    for key, label, *_ in EFFECTS:
        e = [M[m]["effects"][key] for m in MAIN]
        lines.append(f"{label} & " + " & ".join(ci(x["mean"], x["lo"], x["hi"]) for x in e) + r" \\")
    lines.append(r"\hline")
    for key, label, *_ in CONFLICTS:
        c = [M[m]["conflicts"][key] for m in MAIN]
        lines.append(f"{label} & " + " & ".join(f"{x['k']}/{x['n']}" for x in c) + r" \\")
    lines.append(r"$R$ picks the gold tool & " + " & ".join(f"{M[m]['own_reasoning_correct']}/30" for m in MAIN) + r" \\")
    (OUT / "tab_rq4_effects.tex").write_text("\n".join(lines) + "\n")

    P = M["phi4_reasoning"]
    lines = [f"{label} & " + ci(P["effects"][k]["mean"], P["effects"][k]["lo"], P["effects"][k]["hi"]) + r" \\"
             for k, label, *_ in EFFECTS] + [r"\hline"]
    lines += [f"{label} & {P['conflicts'][k]['k']}/{P['conflicts'][k]['n']}" + r" \\" for k, label, *_ in CONFLICTS]
    lines.append(r"$R$ picks the gold tool & " + f"{P['own_reasoning_correct']}/30" + r" \\")
    (OUT / "tab_rq4_effects_phi.tex").write_text("\n".join(lines) + "\n")

    lines = []
    for c, label in CONDITIONS:
        lines.append(f"{label} & " + " & ".join(
            f"{M[m]['mean_p_gold'][c]:.2f} / {M[m]['top1'][c]:.2f}" for m, *_ in MODELS) + r" \\")
    (OUT / "tab_rq4_conditions.tex").write_text("\n".join(lines) + "\n")

    lines = []
    for m, label, _ in MODELS:
        s = M[m]["order_test"]
        if not s:
            continue
        for k, name in SWAP:
            e = s["effects"][k]
            lines.append(f"{label} & {name} & " + " & ".join(
                ci(e[x]["mean"], e[x]["lo"], e[x]["hi"]) for x in ("before", "after", "after - before")) + r" \\")
        lines.append(r"\hline")
    (OUT / "tab_rq4_order.tex").write_text("\n".join(lines) + "\n")

    ex = nums["example_t14_a1"]
    lines = []
    for c, label in CONDITIONS:
        lines.append(f"{label} & " + " & ".join(f"{ex[m]['p_gold'][c]:.2f}" for m, *_ in MODELS) + r" \\")
    (OUT / "tab_rq4_example.tex").write_text("\n".join(lines) + "\n")

    order_figure({m: M[m]["order_test"] for m, *_ in MODELS}, OUT / "fig_rq4_order.pdf")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
