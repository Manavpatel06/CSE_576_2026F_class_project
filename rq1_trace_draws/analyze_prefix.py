"""Analyze prefix_scores.jsonl: when is the next-tool decision formed inside a reasoning trace?

CPU only. Per trace, compares the top tool after the first X% of the reasoning with the top tool
after the full trace (from scores.jsonl, kind=draw) and with context only (kind=ctx).

  settled(X)   share of traces whose top tool at X% already equals their full-trace top tool
  p_gt(X)      mean P(gold tool) at X%
  gold(X)      share of traces whose top tool at X% is the gold tool

Reported overall, for points where the 8 draws split vs. agree, and for traces whose full trace
reaches gold vs. not. Also checks that the re-scored 100% prefix reproduces scores.jsonl.

  python analyze_prefix.py            # writes analysis_prefix/ (summary.json, curve.csv, fig_prefix.png)
"""
import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from score_traces import load_jsonl

HERE = Path(__file__).resolve().parent


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def build(prefix_rows, score_rows):
    """Returns (records per trace, ctx per point, max |p_gt diff| of the 100% re-score)."""
    full = {(r["id"], r["draw"]): r for r in score_rows if r["kind"] == "draw"}
    ctx = {r["id"]: r for r in score_rows if r["kind"] == "ctx"}
    by_trace = defaultdict(dict)
    for r in prefix_rows:
        by_trace[(r["id"], r["draw"])][r["frac"]] = r
    recs, check = [], []
    for key, fr in sorted(by_trace.items()):
        if key not in full or key[0] not in ctx:
            continue
        f = full[key]
        if 1.0 in fr:
            check.append(abs(fr[1.0]["p_gt"] - f["p_gt"]))
        levels = {0.0: ctx[key[0]], **fr}
        levels[1.0] = f  # the original full-trace score is the reference
        recs.append({"id": key[0], "draw": key[1], "gt": f["gt_tool"], "final_top": f["top_tool"],
                     "final_gold": f["top_is_gt"], "levels": levels})
    return recs, ctx, (max(check) if check else float("nan")), len(check)


def split_points(recs):
    tops = defaultdict(set)
    for r in recs:
        tops[r["id"]].add(r["final_top"])
    return {pid for pid, s in tops.items() if len(s) > 1}


def curve(recs, fracs):
    out = []
    for x in fracs:
        rows = [r for r in recs if x in r["levels"]]
        out.append({"frac": x, "n": len(rows),
                    "settled": mean(r["levels"][x]["top_tool"] == r["final_top"] for r in rows),
                    "gold": mean(r["levels"][x]["top_tool"] == r["gt"] for r in rows),
                    "p_gt": mean(math.exp(r["levels"][x]["logp"][r["gt"]]) for r in rows)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix-scores", default=str(HERE / "prefix_scores.jsonl"))
    ap.add_argument("--scores", default=str(HERE / "scores.jsonl"))
    ap.add_argument("--outdir", default=str(HERE / "analysis_prefix"))
    args = ap.parse_args(argv)

    recs, ctx, maxdiff, nchk = build(load_jsonl(args.prefix_scores), load_jsonl(args.scores))
    if not recs:
        print("ERROR: no traces with both prefix scores and full scores", file=sys.stderr)
        return 1
    fracs = sorted({x for r in recs for x in r["levels"]})
    split = split_points(recs)
    groups = {
        "all traces": recs,
        "points where draws split": [r for r in recs if r["id"] in split],
        "points where draws agree": [r for r in recs if r["id"] not in split],
        "full trace reaches gold": [r for r in recs if r["final_gold"]],
        "full trace misses gold": [r for r in recs if not r["final_gold"]],
    }
    summary = {"n_traces": len(recs), "n_points": len({r["id"] for r in recs}), "n_split_points": len(split),
               "check_100pct_max_abs_p_gt_diff": maxdiff, "check_100pct_n": nchk,
               "curves": {g: curve(rs, fracs) for g, rs in groups.items()}}

    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    json.dump(summary, open(out / "summary.json", "w"), indent=2)
    with open(out / "curve.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "frac", "n", "settled", "gold", "p_gt"])
        for g, c in summary["curves"].items():
            for row in c:
                w.writerow([g, row["frac"], row["n"], round(row["settled"], 4), round(row["gold"], 4), round(row["p_gt"], 4)])

    print(f"{summary['n_traces']} traces at {summary['n_points']} points ({len(split)} split points)")
    print(f"check: re-scored 100% prefix vs scores.jsonl, max |dp_gt| = {maxdiff:.4f} over {nchk} traces")
    for g, c in summary["curves"].items():
        print(f"\n-- {g} (n={c[0]['n']})")
        print("   reasoning kept  " + "  ".join(f"{int(r['frac'] * 100):>5d}%" for r in c))
        print("   settled         " + "  ".join(f"{r['settled']:6.2f}" for r in c))
        print("   top is gold     " + "  ".join(f"{r['gold']:6.2f}" for r in c))
        print("   mean P(gold)    " + "  ".join(f"{r['p_gt']:6.2f}" for r in c))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6, 4))
        styles = {"points where draws split": ("#c0392b", "-"), "points where draws agree": ("#7f8c8d", "-"),
                  "all traces": ("#2c3e50", "--")}
        for g, (col, ls) in styles.items():
            c = summary["curves"][g]
            ax.plot([r["frac"] * 100 for r in c], [r["settled"] for r in c], ls, color=col, marker="o",
                    label=f"{g} (n={c[0]['n']})")
        ax.set_xlabel("% of the reasoning trace kept")
        ax.set_ylabel("share of traces already at their final tool")
        ax.set_ylim(0, 1.02)
        ax.set_title("When does the next-tool decision form?")
        ax.legend(frameon=False, fontsize=8, loc="lower right")
        fig.tight_layout()
        fig.savefig(out / "fig_prefix.png", dpi=150)
        print(f"\nfigure written: {out / 'fig_prefix.png'}")
    except ImportError:
        print("\n(matplotlib not available: figure skipped)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
