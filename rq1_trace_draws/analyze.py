"""Turn scores.jsonl (+ traces.jsonl, points.json) into the results of the trace-draw experiment.

CPU only; no model. Writes into --outdir (default analysis/):
  per_point.csv    one row per decision point: how often the N sampled traces reach the gold tool,
                   whether they disagree about the tool, agreement, entropy decomposition, ...
  summary.json     the aggregate numbers (overall, by tier, by tool type, optionally by pass-rate bucket)
  annotate.csv     one row per trace at points where draws disagree, with empty columns to hand-tag
  fig_*.png        figures (skipped with a note if matplotlib is unavailable)
and prints a plain-text summary.

Key quantities (per point, over its N draws; "top tool" = argmax of the 14-tool distribution):
  r_hat           fraction of draws whose top tool is the gold tool (Wilson 95% interval alongside)
  split           True if the draws do not all agree on the top tool
  trace_agree     probability two independent draws pick the same top tool (1 - this = resample flip rate)
  action_agree    probability two samples from ONE fixed trace's distribution pick the same tool
  mutual_info     H(mean distribution) - mean H(each draw's distribution): uncertainty due to the trace
  within_entropy  mean H(each draw's distribution): uncertainty left once the trace is fixed
"""
import argparse
import csv
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAN = float("nan")


# ---------- small statistics helpers ----------

def wilson(k, n, z=1.96):
    if n == 0:
        return NAN, NAN
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def pairwise_agreement(tops):
    n = len(tops)
    if n < 2:
        return NAN
    return sum(v * (v - 1) / 2 for v in Counter(tops).values()) / (n * (n - 1) / 2)


def entropy_p(probs):
    return -sum(p * math.log(p) for p in probs if p > 0)


def mean(xs):
    xs = [x for x in xs if x == x]  # drop NaN
    return sum(xs) / len(xs) if xs else NAN


def cluster_bootstrap_ci(values_by_cluster, n_boot, seed):
    """95% percentile CI for the mean of point-level values, resampling whole clusters (tasks)."""
    clusters = list(values_by_cluster)
    if len(clusters) < 2:
        return NAN, NAN
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        vals = []
        for _ in clusters:
            vals += values_by_cluster[rng.choice(clusters)]
        means.append(sum(vals) / len(vals))
    means.sort()
    return means[int(0.025 * (n_boot - 1))], means[int(round(0.975 * (n_boot - 1)))]


# ---------- per-point statistics ----------

def point_stats(point, draws, ctx, stored, traces, drop_truncated=False):
    """draws: score records of kind 'draw' for this point; ctx / stored: score records or None;
    traces: {draw_index: trace record} (may be empty)."""
    if drop_truncated:
        draws = [d for d in draws if not traces.get(d["draw"], {}).get("truncated", False)]
    n = len(draws)
    row = {"id": point["id"], "task_id": point["task_id"], "k": point["k"], "tier": point["tier"],
           "gt_tool_type": point["gt_tool_type"], "gt_tool": point["gt_tool"], "n_draws": n}
    row["n_truncated"] = sum(1 for d in draws if traces.get(d["draw"], {}).get("truncated", False))
    if n == 0:
        return row
    tops = [d["top_tool"] for d in draws]
    counts = Counter(tops)
    k_gt = sum(1 for d in draws if d["top_is_gt"])
    lo, hi = wilson(k_gt, n)
    probs = [{t: math.exp(v) for t, v in d["logp"].items()} for d in draws]
    mean_dist = {t: sum(p[t] for p in probs) / n for t in probs[0]}
    h_mean = entropy_p(mean_dist.values())
    h_within = mean([entropy_p(p.values()) for p in probs])
    gt_tokens = [traces[d["draw"]]["n_tokens"] for d in draws if d["top_is_gt"] and traces.get(d["draw"], {}).get("n_tokens")]
    bad_tokens = [traces[d["draw"]]["n_tokens"] for d in draws if not d["top_is_gt"] and traces.get(d["draw"], {}).get("n_tokens")]
    texts = [traces[d["draw"]]["trace"] for d in draws if d["draw"] in traces]
    row.update({
        "r_hat": k_gt / n, "r_lo": lo, "r_hi": hi,
        "mean_p_gt": mean([d["p_gt"] for d in draws]),
        "gt_label": "all_gt" if k_gt == n else ("none_gt" if k_gt == 0 else "mixed_gt"),
        "split": len(counts) > 1, "n_distinct_top": len(counts),
        "majority_top": counts.most_common(1)[0][0], "majority_frac": counts.most_common(1)[0][1] / n,
        "trace_agree": pairwise_agreement(tops),
        "action_agree": mean([sum(p * p for p in pr.values()) for pr in probs]),
        "mutual_info": max(0.0, h_mean - h_within), "within_entropy": h_within, "mean_entropy": h_mean,
        "n_unique_traces": len(set(texts)) if texts else None,
        "len_gt_minus_bad": (mean(gt_tokens) - mean(bad_tokens)) if gt_tokens and bad_tokens else NAN,
        "ctx_p_gt": ctx["p_gt"] if ctx else NAN, "ctx_top": ctx["top_tool"] if ctx else None,
        "stored_p_gt": stored["p_gt"] if stored else NAN, "stored_top": stored["top_tool"] if stored else None,
    })
    row["majority_differs_from_ctx"] = (row["majority_top"] != row["ctx_top"]) if ctx else None
    row["stored_matches_majority"] = (row["stored_top"] == row["majority_top"]) if stored else None
    return row


# ---------- aggregation ----------

def group_summary(rows, n_boot, seed):
    rows = [r for r in rows if r.get("n_draws", 0) >= 2 and "r_hat" in r]
    if not rows:
        return {"n_points": 0}
    by_task = defaultdict(list)
    for r in rows:
        by_task[r["task_id"]].append(1.0 if r["split"] else 0.0)
    split_lo, split_hi = cluster_bootstrap_ci(by_task, n_boot, seed)
    ta, aa = mean([r["trace_agree"] for r in rows]), mean([r["action_agree"] for r in rows])
    sum_mi, sum_h = sum(r["mutual_info"] for r in rows), sum(r["mean_entropy"] for r in rows)
    maj = [r["majority_differs_from_ctx"] for r in rows if r["majority_differs_from_ctx"] is not None]
    stm = [r["stored_matches_majority"] for r in rows if r["stored_matches_majority"] is not None]
    return {
        "n_points": len(rows), "n_tasks": len(by_task), "n_draws_total": sum(r["n_draws"] for r in rows),
        "n_truncated_draws": sum(r["n_truncated"] for r in rows),
        "split_share": mean([1.0 if r["split"] else 0.0 for r in rows]),
        "split_share_ci_cluster_bootstrap": [split_lo, split_hi],
        "n_split_points": sum(1 for r in rows if r["split"]),
        "n_mixed_gt_points": sum(1 for r in rows if r["gt_label"] == "mixed_gt"),
        "mean_r_hat": mean([r["r_hat"] for r in rows]),
        "mean_trace_agree": ta, "resample_flip_rate": 1 - ta if ta == ta else NAN,
        "mean_action_agree": aa,
        "mean_mutual_info_nats": mean([r["mutual_info"] for r in rows]),
        "mean_within_entropy_nats": mean([r["within_entropy"] for r in rows]),
        "between_trace_share_of_uncertainty": (sum_mi / sum_h) if sum_h > 0 else NAN,
        "share_majority_differs_from_ctx": mean([1.0 if m else 0.0 for m in maj]) if maj else NAN,
        "share_stored_matches_majority": mean([1.0 if m else 0.0 for m in stm]) if stm else NAN,
        "mean_len_gt_minus_bad_tokens_at_mixed_points": mean([r["len_gt_minus_bad"] for r in rows if r["gt_label"] == "mixed_gt"]),
    }


def build_summary(rows, n_boot, seed, buckets=None):
    out = {"overall": group_summary(rows, n_boot, seed), "by_tier": {}, "by_tool_type": {}}
    for tier in sorted({r["tier"] for r in rows}):
        out["by_tier"][tier] = group_summary([r for r in rows if r["tier"] == tier], n_boot, seed)
    for typ in sorted({r["gt_tool_type"] for r in rows}):
        out["by_tool_type"][typ] = group_summary([r for r in rows if r["gt_tool_type"] == typ], n_boot, seed)
    if buckets:
        out["by_bucket"] = {}
        for b in sorted(set(buckets.values())):
            sub = [r for r in rows if buckets.get(str(r["task_id"])) == b]
            out["by_bucket"][b] = group_summary(sub, n_boot, seed)
        out["n_points_without_bucket"] = sum(1 for r in rows if str(r["task_id"]) not in buckets)
    return out


# ---------- I/O ----------

def load_jsonl(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def load_buckets(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not {"task_id", "bucket"} <= set(reader.fieldnames or []):
            raise ValueError("buckets CSV needs columns task_id,bucket")
        return {str(r["task_id"]).strip(): r["bucket"].strip() for r in reader}


def gather(points, scores, traces, drop_truncated=False):
    by_id = defaultdict(lambda: {"draw": [], "ctx": None, "stored_R": None})
    for s in scores:
        if s["kind"] == "draw":
            by_id[s["id"]]["draw"].append(s)
        else:
            by_id[s["id"]][s["kind"]] = s
    tr = defaultdict(dict)
    for t in traces:
        tr[t["id"]][t["draw"]] = t
    rows = []
    for p in sorted(points, key=lambda p: p["run_order"]):
        if p["id"] not in by_id:
            continue
        e = by_id[p["id"]]
        rows.append(point_stats(p, sorted(e["draw"], key=lambda d: d["draw"]), e["ctx"], e["stored_R"],
                                tr[p["id"]], drop_truncated))
    return rows


def write_csv(path, rows, fields=None):
    fields = fields or list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def annotate_rows(rows, scores, traces):
    split_ids = {r["id"] for r in rows if r.get("split")}
    tr = {(t["id"], t["draw"]): t for t in traces}
    out = []
    for s in sorted((s for s in scores if s["kind"] == "draw" and s["id"] in split_ids),
                    key=lambda s: (s["id"], s["draw"])):
        t = tr.get((s["id"], s["draw"]), {})
        text = (t.get("trace") or "").replace("\n", " | ")
        out.append({"id": s["id"], "draw": s["draw"], "gt_tool": s["gt_tool"], "top_tool": s["top_tool"],
                    "top_is_gt": s["top_is_gt"], "p_gt": round(s["p_gt"], 4), "n_tokens": t.get("n_tokens"),
                    "truncated": t.get("truncated"), "trace_head": text[:400], "trace_tail": text[-400:],
                    "intent (lookup/ask_user/act/other)": "", "acceptable (y/n)": ""})
    return out


# ---------- figures ----------

def make_figures(rows, outdir):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return "matplotlib not available: figures skipped"
    rows = [r for r in rows if r.get("n_draws", 0) >= 2 and "r_hat" in r]
    if not rows:
        return "no points with >= 2 draws: figures skipped"
    colors = {"A1": "#c0392b", "A2": "#e67e22", "B": "#2e86c1", "C": "#7f8c8d"}
    order = sorted(rows, key=lambda r: (["A1", "A2", "B", "C"].index(r["tier"]) if r["tier"] in colors else 9, r["r_hat"], r["id"]))

    fig, ax = plt.subplots(figsize=(max(7, 0.32 * len(order)), 4.2))
    for i, r in enumerate(order):
        ax.errorbar(i, r["r_hat"], yerr=[[r["r_hat"] - r["r_lo"]], [r["r_hi"] - r["r_hat"]]], fmt="o",
                    color=colors.get(r["tier"], "k"), capsize=2, ms=5)
        if r["ctx_p_gt"] == r["ctx_p_gt"]:
            ax.plot(i, r["ctx_p_gt"], marker="_", ms=10, color="k", alpha=0.6)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([r["id"] for r in order], rotation=90, fontsize=7)
    ax.set_ylabel("fraction of sampled traces reaching the gold tool")
    ax.set_ylim(-0.05, 1.05)
    ax.set_title("Per point: fresh traces (dot, Wilson 95% CI) vs context-only P(gold) (dash)")
    for tier, c in colors.items():
        ax.plot([], [], "o", color=c, label=f"tier {tier}")
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=4, frameon=False)
    fig.tight_layout()
    fig.savefig(Path(outdir) / "fig_per_point.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.6, 4.4))
    for r in rows:
        ax.scatter(r["action_agree"], r["trace_agree"], color=colors.get(r["tier"], "k"), s=28, alpha=0.8)
    ax.plot([0, 1], [0, 1], ls=":", color="gray")
    ax.set_xlabel("action agreement (one fixed trace)")
    ax.set_ylabel("trace agreement (independent traces)")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.02)
    ax.set_title("Below the diagonal: the trace draw moves the decision more than action sampling does", fontsize=7)
    fig.tight_layout()
    fig.savefig(Path(outdir) / "fig_agreement.png", dpi=150)
    plt.close(fig)

    tiers = [t for t in colors if any(r["tier"] == t for r in rows)]
    fig, ax = plt.subplots(figsize=(4.6, 3.8))
    shares = [mean([1.0 if r["split"] else 0.0 for r in rows if r["tier"] == t]) for t in tiers]
    ns = [sum(1 for r in rows if r["tier"] == t) for t in tiers]
    ax.bar(range(len(tiers)), shares, color=[colors[t] for t in tiers])
    ax.set_xticks(range(len(tiers)))
    ax.set_xticklabels([f"{t}\n(n={n})" for t, n in zip(tiers, ns)])
    ax.set_ylabel("share of points where draws disagree on the tool")
    ax.set_ylim(0, 1)
    fig.tight_layout()
    fig.savefig(Path(outdir) / "fig_split_by_tier.png", dpi=150)
    plt.close(fig)
    return "figures written"


# ---------- reporting ----------

def fmt(x, nd=3):
    return "n/a" if x is None or x != x else f"{x:.{nd}f}"


def print_summary(summary, rows, log=print):
    o = summary["overall"]
    if o["n_points"] == 0:
        log("No points with at least 2 scored draws yet.")
        return
    lo, hi = o["split_share_ci_cluster_bootstrap"]
    log(f"\n== OVERALL: {o['n_points']} points ({o['n_tasks']} tasks), {o['n_draws_total']} draws, "
        f"{o['n_truncated_draws']} truncated")
    log(f"Draws disagree on the top tool at {o['n_split_points']}/{o['n_points']} points "
        f"({fmt(o['split_share'])}, 95% CI by task bootstrap [{fmt(lo)}, {fmt(hi)}])")
    log(f"Mean fraction of draws reaching the gold tool: {fmt(o['mean_r_hat'])}; "
        f"points where some but not all draws reach gold: {o['n_mixed_gt_points']}")
    log(f"Trace agreement {fmt(o['mean_trace_agree'])} -> resample flip rate {fmt(o['resample_flip_rate'])} "
        f"(noise floor for edit experiments); action agreement under a fixed trace {fmt(o['mean_action_agree'])}")
    log(f"Uncertainty split: within-trace {fmt(o['mean_within_entropy_nats'])} nats, trace-driven (mutual info) "
        f"{fmt(o['mean_mutual_info_nats'])} nats; between-trace share {fmt(o['between_trace_share_of_uncertainty'])}")
    log(f"Majority-draw tool differs from context-only tool at {fmt(o['share_majority_differs_from_ctx'])} of points; "
        f"Prem's stored single trace matches the majority at {fmt(o['share_stored_matches_majority'])}")
    for name, key in (("tier", "by_tier"), ("tool type", "by_tool_type"), ("bucket", "by_bucket")):
        if key in summary and summary[key]:
            log(f"\n-- by {name}")
            for g, s in summary[key].items():
                if s["n_points"]:
                    log(f"  {g:10s} n={s['n_points']:2d} split={fmt(s['split_share'])} mean_r_hat={fmt(s['mean_r_hat'])} "
                        f"trace_agree={fmt(s['mean_trace_agree'])}")
    b = summary["by_tier"].get("B")
    if b and b["n_points"] and b["n_split_points"]:
        log("\nCAUTION: tier B (controls where context and trace agreed) shows disagreement; check the pipeline.")
    a2 = summary["by_tier"].get("A2")
    if a2 and a2["n_points"]:
        log("NOTE: tier A2 points were chosen because one earlier draw went wrong; fresh draws are expected to "
            "regress upward, so don't read A2 alone as typical.")
    incomplete = [r["id"] for r in rows if r.get("n_draws", 0) < max(x.get("n_draws", 0) for x in rows)]
    if incomplete:
        log(f"\nPoints with fewer draws than the maximum: {incomplete}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", default=str(HERE / "scores.jsonl"))
    ap.add_argument("--traces", default=str(HERE / "traces.jsonl"))
    ap.add_argument("--points", default=str(HERE / "points.json"))
    ap.add_argument("--buckets", default=None, help="CSV with columns task_id,bucket (e.g. Ishita's pass-rate buckets)")
    ap.add_argument("--outdir", default=str(HERE / "analysis"))
    ap.add_argument("--min-draws", type=int, default=2)
    ap.add_argument("--drop-truncated", action="store_true")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    try:
        points = json.load(open(args.points, encoding="utf-8"))
        scores, traces = load_jsonl(args.scores), load_jsonl(args.traces)
        if not scores:
            raise ValueError(f"no scores found in {args.scores}; run score_traces.py first")
        buckets = load_buckets(args.buckets) if args.buckets else None
    except (ValueError, OSError, KeyError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    rows = gather(points, scores, traces, args.drop_truncated)
    rows = [r for r in rows if r["n_draws"] >= args.min_draws]
    if not rows:
        print("ERROR: no point has enough scored draws", file=sys.stderr)
        return 1
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    summary = build_summary(rows, args.bootstrap, args.seed, buckets)
    write_csv(out / "per_point.csv", rows)
    with open(out / "summary.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2)
    ann = annotate_rows(rows, scores, traces)
    if ann:
        write_csv(out / "annotate.csv", ann)
    print_summary(summary, rows)
    print("\n" + make_figures(rows, out))
    print(f"outputs in {out}: per_point.csv, summary.json" + (", annotate.csv" if ann else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
