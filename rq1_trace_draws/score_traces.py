"""Score the next-tool distribution after each sampled trace (the scoring half of the experiment).

For every point that has traces in traces.jsonl it scores three kinds of prefill, each ending at
the opening of Qwen3's tool-call syntax, and records log P(tool) over the 14 airline tools:
  ctx       empty reasoning (context only)             -> what the context alone gives
  stored_R  Prem's single stored reasoning sample      -> lets us validate against rq4_scores.csv
  draw      each freshly sampled trace from traces.jsonl
Output is scores.jsonl, one line per (id, kind, draw); resumable like sample_traces.py.

The model is hidden behind a score function so everything but the last step is testable without a GPU.

  python score_traces.py --validate           # GPU: reproduce Prem's ctx and ctx+R numbers first
  python score_traces.py                      # GPU: score everything in traces.jsonl
"""
import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


# ---------- pure helpers ----------

def entropy(logp):
    """Shannon entropy (nats) of a distribution given as {tool: log-prob}."""
    return -sum(math.exp(v) * v for v in logp.values() if math.exp(v) > 0)


def summarize(logp, gt):
    top = max(logp, key=logp.get)
    return {"logp": logp, "p_gt": math.exp(logp[gt]), "top_tool": top,
            "top_is_gt": top == gt, "entropy": entropy(logp)}


def load_jsonl(path):
    if not Path(path).exists():
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.append(json.loads(line))
    return out


def load_snapshots(path):
    return {s["id"]: s for s in load_jsonl(path)}


def plan(points, snaps, traces):
    """Jobs in run order, only for points that have traces. kind in ctx / stored_R / draw."""
    by_id = {}
    for t in traces:
        by_id.setdefault(t["id"], []).append(t)
    jobs = []
    for p in sorted(points, key=lambda p: p["run_order"]):
        if p["id"] not in by_id:
            continue
        s = snaps[p["id"]]
        jobs.append({"id": p["id"], "kind": "ctx", "draw": None, "text": ""})
        jobs.append({"id": p["id"], "kind": "stored_R", "draw": None, "text": s["reasoning"]})
        for t in sorted(by_id[p["id"]], key=lambda t: t["draw"]):
            jobs.append({"id": p["id"], "kind": "draw", "draw": t["draw"], "text": t["trace"]})
    return jobs


def load_done(path, model):
    keys = set()
    for r in load_jsonl(path):
        if r["model"] != model:
            raise ValueError(f"{path} holds scores from {r['model']!r}, not {model!r}; use a different --out")
        keys.add((r["id"], r["kind"], r["draw"]))
    return keys


def run(jobs, snaps, done, score_fn, out_path, model, log=print):
    todo = [j for j in jobs if (j["id"], j["kind"], j["draw"]) not in done]
    log(f"{len(jobs)} planned, {len(jobs) - len(todo)} already done, {len(todo)} to score")
    with open(out_path, "a", encoding="utf-8", newline="\n") as f:
        for i, j in enumerate(todo, 1):
            s = snaps[j["id"]]
            rec = {"id": j["id"], "kind": j["kind"], "draw": j["draw"], "model": model,
                   "gt_tool": s["gt_tool"], **summarize(score_fn(s, j["text"]), s["gt_tool"])}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            os.fsync(f.fileno())
            if i % 10 == 0 or i == len(todo):
                log(f"[{i}/{len(todo)}] {j['id']} {j['kind']} {j['draw']} p_gt={rec['p_gt']:.3f}")


def validate(ids, snaps, csv_rows, score_fn, tol):
    """Score ctx and stored_R for the given ids and compare with Prem's CSV (conditions ctx, ctx+R).
    Returns (rows, ok). ok = top tool agrees everywhere and max |dp_gt| <= tol."""
    ref = {(r["snapshot"], r["condition"]): r for r in csv_rows}
    rows, ok = [], True
    for sid in ids:
        s = snaps[sid]
        for cond, text in (("ctx", ""), ("ctx+R", s["reasoning"])):
            mine = summarize(score_fn(s, text), s["gt_tool"])
            theirs = ref[(sid, cond)]
            d = abs(mine["p_gt"] - float(theirs["p_gt"]))
            same = mine["top_tool"] == theirs["top_tool"]
            ok = ok and same and d <= tol
            rows.append({"id": sid, "cond": cond, "p_gt_mine": mine["p_gt"], "p_gt_prem": float(theirs["p_gt"]),
                         "abs_diff": d, "top_mine": mine["top_tool"], "top_prem": theirs["top_tool"], "same_top": same})
    return rows, ok


def self_check(ids, snaps, fast_fn, ref_fn, tol):
    """Model-independent check (for models other than Prem's Qwen3-14B, where rq4_scores.csv
    does not apply): the fast cached scorer must agree with the slow full-forward reference.
    Returns (rows, ok). ok = same top tool everywhere and max |dp_gt| <= tol."""
    rows, ok = [], True
    for sid in ids:
        s = snaps[sid]
        for cond, text in (("ctx", ""), ("ctx+R", s["reasoning"])):
            fast = summarize(fast_fn(s, text), s["gt_tool"])
            ref = summarize(ref_fn(s, text), s["gt_tool"])
            d = abs(fast["p_gt"] - ref["p_gt"])
            same = fast["top_tool"] == ref["top_tool"]
            ok = ok and same and d <= tol
            rows.append({"id": sid, "cond": cond, "p_gt_fast": fast["p_gt"], "p_gt_ref": ref["p_gt"],
                         "abs_diff": d, "top_fast": fast["top_tool"], "top_ref": ref["top_tool"], "same_top": same})
    return rows, ok


# ---------- the real model ----------

def make_real_scorer(model_name, dtype, replay_path, nocache, with_ref=False):
    sys.path.insert(0, str(HERE / "vendor"))
    import common

    replay = common.load_replay(replay_path)
    names = common.tool_names(replay)
    tok, model = common.load_model(model_name, dtype)
    problems = common.check_template(tok)
    if problems:
        raise ValueError(f"{model_name}: chat template is not the Qwen3 format the scorer prefills: {problems}")
    scorer = common.ToolScorer(model, tok, names)

    def make(fn):
        def score_fn(snap, text):
            base = common.render(tok, snap["system"], snap["messages"], replay["tools"], thinking=True)
            return fn(common.assistant_prefix(base, text))
        return score_fn

    fast = make(scorer.score_nocache if nocache else scorer.score)
    return (fast, make(scorer.score_nocache)) if with_ref else fast


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--points", default=str(HERE / "points.json"))
    ap.add_argument("--snapshots", default=str(HERE / "inputs" / "snapshots.jsonl"))
    ap.add_argument("--traces", default=str(HERE / "traces.jsonl"))
    ap.add_argument("--prem-scores", default=str(HERE / "inputs" / "rq4_scores.csv"))
    ap.add_argument("--replay", default=str(HERE / "vendor" / "airline_replay.json"))
    ap.add_argument("--out", default=str(HERE / "scores.jsonl"))
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--nocache", action="store_true", help="use the slow full-forward reference scorer")
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--self-check", action="store_true",
                    help="for non-14B models: compare cached vs full-forward scorer on --validate-ids")
    ap.add_argument("--validate-ids", nargs="+", default=["t17_a1", "t48_a0", "t42_a8"])
    ap.add_argument("--tol", type=float, default=0.05)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    try:
        snaps = load_snapshots(args.snapshots)
        points = json.load(open(args.points, encoding="utf-8"))
        if args.validate or args.self_check:
            ids = args.validate_ids
        else:
            traces = load_jsonl(args.traces)
            jobs = plan(points, snaps, traces)
            done = load_done(args.out, args.model)
            todo = [j for j in jobs if (j["id"], j["kind"], j["draw"]) not in done]
            if args.dry_run:
                print(f"{len(traces)} traces on disk -> {len(jobs)} scoring jobs, {len(jobs) - len(todo)} done, {len(todo)} to go")
                return 0
    except (ValueError, OSError, KeyError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    try:
        score_fn = make_real_scorer(args.model, args.dtype, args.replay, args.nocache, with_ref=args.self_check)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    if args.self_check:
        fast_fn, ref_fn = score_fn
        rows, ok = self_check(ids, snaps, fast_fn, ref_fn, args.tol)
        for r in rows:
            print(f"{r['id']:8s} {r['cond']:6s} p_gt fast={r['p_gt_fast']:.4f} ref={r['p_gt_ref']:.4f} "
                  f"diff={r['abs_diff']:.4f} top fast={r['top_fast']} ref={r['top_ref']} same={r['same_top']}")
        print("SELF-CHECK", "PASSED" if ok else "FAILED", f"(tol={args.tol})")
        return 0 if ok else 2
    if args.validate:
        with open(args.prem_scores, newline="", encoding="utf-8") as f:
            rows, ok = validate(ids, snaps, list(csv.DictReader(f)), score_fn, args.tol)
        for r in rows:
            print(f"{r['id']:8s} {r['cond']:6s} p_gt mine={r['p_gt_mine']:.4f} prem={r['p_gt_prem']:.4f} "
                  f"diff={r['abs_diff']:.4f} top mine={r['top_mine']} prem={r['top_prem']} same={r['same_top']}")
        print("VALIDATION", "PASSED" if ok else "FAILED", f"(tol={args.tol})")
        return 0 if ok else 2
    run(jobs, snaps, done, score_fn, args.out, args.model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
