"""Compare the RQ4 results across models (Qwen3-14B, Qwen3.6-27B, Phi-4-reasoning).

Every model is scored on the same decision points (contexts from data/snapshots.jsonl),
each with its own reasoning, so the numbers are paired across models.

Reads every results folder that has rq4_scores.csv (results/ for Qwen3-14B and
results/<tag>/ for the others) and writes:
  results/models/compare_models.md    tables: P(gold) per condition, key effects with
                                      95% bootstrap CIs, conflict outcomes, robustness
  results/models/compare_models.png   key effects per model

  python compare_models.py
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from analyze import boot_ci, condition_table, conflict_outcomes, fmt  # noqa: E402
from common import BASE_MODEL, CONDITIONS, MODEL_PRESETS, RESULTS_DIR, ROOT, model_paths, preset  # noqa: E402

KEY_EFFECTS = [
    ("Own reasoning vs. none", "ctx+R", "ctx"),
    ("Helper alone (no reasoning)", "ctx+H", "ctx"),
    ("Helper on top of own reasoning", "ctx+H+R", "ctx+R"),
    ("Wrong helper on top of own reasoning", "ctx+Hwrong+R", "ctx+R"),
    ("Last sentence rewritten toward B", "ctx+RtoB", "ctx+R"),
]
# Categorical slots 1-3 of the team chart palette (validated for CVD separation);
# marker shape and value labels carry model identity too, not colour alone.
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
MARKERS = ["o", "s", "D", "^", "v"]
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"


def find_runs(results_root: Path) -> list:
    """[(model, label, results dir, snapshots file)] in a fixed order: base model, presets, others."""
    runs = []
    for d in [results_root] + sorted(p for p in results_root.iterdir() if p.is_dir()):
        if not (d / "rq4_scores.csv").exists():
            continue
        info = json.loads((d / "run_info.json").read_text()) if (d / "run_info.json").exists() else {}
        model = info.get("model", BASE_MODEL if d == results_root else d.name)
        snaps = Path(info.get("snapshots", "")) if info.get("snapshots") else None
        if snaps is not None and not snaps.is_absolute():
            snaps = ROOT / snaps
        if snaps is None or not snaps.exists():
            snaps = model_paths(model)[0]
        runs.append((model, info.get("label", preset(model)["label"]), d, snaps))
    order = {m: i for i, m in enumerate(MODEL_PRESETS)}
    return sorted(runs, key=lambda r: (order.get(r[0], len(order)), r[1]))


def effects(df: pd.DataFrame) -> dict:
    wide = df.pivot(index="snapshot", columns="condition", values="p_gt")
    out = {}
    for label, a, b in KEY_EFFECTS:
        if a in wide and b in wide:
            out[label] = boot_ci(wide[a] - wide[b])
    return out


def overview_row(label, df):
    r = df[df.condition == "ctx+R"]
    return {"model": label, "snapshots": r.snapshot.nunique(),
            "own reasoning picks gold": r.top_is_gt.mean(),
            "mean reasoning tokens (after masking)": r.reasoning_tokens.mean(),
            "reasoning hit the token cap": int(r.truncated.astype(str).str.lower().eq("true").sum())}


def plot(eff: dict, labels: list, path: Path):
    rows = [e[0] for e in KEY_EFFECTS]
    fig, ax = plt.subplots(figsize=(8.6, 0.95 * len(rows) + 1.6), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axvline(0, color=INK2, linewidth=1)
    k = len(labels)
    offs = np.linspace(-0.24, 0.24, k) if k > 1 else [0.0]
    for mi, label in enumerate(labels):
        for ri, row in enumerate(rows):
            if row not in eff[label]:
                continue
            m, lo, hi = eff[label][row]
            y = len(rows) - 1 - ri - offs[mi]  # first model on top, matching the legend order
            ax.plot([lo, hi], [y, y], color=COLORS[mi], linewidth=2, solid_capstyle="round")
            ax.plot(m, y, MARKERS[mi], color=COLORS[mi], markersize=8, markeredgecolor=SURFACE,
                    markeredgewidth=2, label=label if ri == 0 else None)
            ax.text(max(hi, 0) + 0.02, y, "0.00" if abs(m) < 0.005 else f"{m:+.2f}", va="center",
                    color=INK, fontsize=8.5)  # right of the CI and of the zero line
    ax.set_yticks(range(len(rows)), rows[::-1], color=INK)
    ext = max(abs(v) for e in eff.values() for (_, lo, hi) in e.values() for v in (lo, hi))
    lim = min(1.05, max(0.5, ext + 0.15))
    ax.set_xlim(-lim, lim)
    ax.set_xlabel("Change in P(ground-truth tool), mean with 95% bootstrap CI", color=INK2)
    ax.set_title("RQ4 key effects by model (same decision points)", color=INK, loc="left", pad=30)
    ax.legend(ncol=k, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), labelcolor=INK,
              handletextpad=0.4, columnspacing=1.4, borderaxespad=0.3)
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

    runs = find_runs(root)
    if not runs:
        raise SystemExit(f"no rq4_scores.csv under {root}")
    data = {label: pd.read_csv(d / "rq4_scores.csv") for _, label, d, _ in runs}
    labels = [r[1] for r in runs]
    common_ids = set.intersection(*(set(df.snapshot) for df in data.values()))
    data_c = {k: v[v.snapshot.isin(common_ids)] for k, v in data.items()}

    over = pd.DataFrame([overview_row(label, data_c[label]) for label in labels])

    pg = pd.DataFrame({"condition": [c[0] for c in CONDITIONS], "what it tests": [c[3] for c in CONDITIONS]})
    top1 = pg.copy()
    for label in labels:
        ct = condition_table(data_c[label]).set_index("condition")
        pg[label] = pg.condition.map(ct["mean P(gt)"])
        top1[label] = top1.condition.map(ct["top-1 = gt"])

    eff = {label: effects(data_c[label]) for label in labels}
    eff_rows = []
    for name, a, b in KEY_EFFECTS:
        row = {"effect": name, "comparison": f"{a} − {b}"}
        for label in labels:
            if name in eff[label]:
                m, lo, hi = eff[label][name]
                row[label] = f"{m:+.2f} [{lo:+.2f}, {hi:+.2f}]"
        eff_rows.append(row)

    conf_rows = []
    for label in labels:
        co = conflict_outcomes(data_c[label])
        for _, r in co.iterrows():
            conf_rows.append({"model": label, "scenario": r.scenario, "n": r.n,
                              "follows reasoning": r["follows reasoning"],
                              "follows helper": r["follows helper"], "other tool": r["other tool"]})

    rob_rows = []
    for label in labels:
        df = data_c[label]
        trunc = df.truncated.astype(str).str.lower().eq("true")
        keep = set(df[(df.condition == "ctx+R") & ~trunc].snapshot)
        e = effects(df[df.snapshot.isin(keep)])
        row = {"model": label, "snapshots kept": len(keep)}
        for name, *_ in KEY_EFFECTS:
            if name in e:
                row[name] = f"{e[name][0]:+.2f}"
        rob_rows.append(row)

    lines = [
        "# RQ4 across models",
        "",
        f"Decision points scored by every model: {len(common_ids)} "
        "(same contexts; each model writes its own reasoning R, so B can differ by model).",
        "",
        "## Overview",
        "",
        fmt(over),
        "",
        "## Mean P(ground-truth tool) per condition",
        "",
        fmt(pg),
        "",
        "## Share of points where the ground-truth tool ranks first",
        "",
        fmt(top1),
        "",
        "## Key effects: mean change in P(gold) [95% bootstrap CI]",
        "",
        fmt(pd.DataFrame(eff_rows)),
        "",
        "## Conflicts (true conflicts only)",
        "",
        fmt(pd.DataFrame(conf_rows)),
        "",
        "## Robustness: key effects without reasoning that hit the token cap",
        "",
        fmt(pd.DataFrame(rob_rows)),
        "",
    ]
    (out / "compare_models.md").write_text("\n".join(lines))
    plot(eff, labels, out / "compare_models.png")
    print(f"Wrote {out / 'compare_models.md'} and compare_models.png ({', '.join(labels)})")


if __name__ == "__main__":
    main()
