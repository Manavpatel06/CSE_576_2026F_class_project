"""Sample N reasoning traces per decision point (the generation half of the experiment).

For each point in points.json (restricted to --tiers, in run order) it generates
--n independent traces from the same frozen snapshot and appends one JSON line
per trace to traces.jsonl. Output is resumable: re-running skips (id, draw)
pairs already on disk, so a job killed by the scheduler can simply be resubmitted.

The model is hidden behind a "generator" function so everything except the last
step can be tested on a laptop. The real generator reuses Prem's pipeline from
vendor/common.py (same chat template, sampler settings T=0.6 / top_p=0.95 /
top_k=20, 1536-token cap, same strip_reasoning) and mirrors his think() in
run_helper_reasoning.py.

  python sample_traces.py --dry-run               # plan only, no model, no GPU
  python sample_traces.py --limit-points 2 --n 2  # smoke test (needs a GPU)
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_TIERS = ["A1", "A2", "B"]
STOP = ["</think>", "<|im_end|>"]


# ---------- planning (pure functions, no model) ----------

def load_points(path):
    pts = json.load(open(path, encoding="utf-8"))
    return sorted(pts, key=lambda p: p["run_order"])


def load_snapshots(path):
    snaps = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                s = json.loads(line)
                snaps[s["id"]] = s
    return snaps


def make_plan(points, tiers, n, base_seed, limit_points=None):
    """List of jobs {id, tier, draw, seed}. Seeds depend only on the snapshot id
    (its index in the sorted list of all ids) and the draw, never on tier or order."""
    if n < 1 or n > 100:
        raise ValueError("--n must be between 1 and 100")
    index = {pid: i for i, pid in enumerate(sorted(p["id"] for p in points))}
    chosen = [p for p in points if p["tier"] in tiers]
    if limit_points is not None:
        chosen = chosen[:limit_points]
    return [{"id": p["id"], "tier": p["tier"], "draw": d,
             "seed": base_seed + 100 * index[p["id"]] + d}
            for p in chosen for d in range(n)]


def load_done(path, model):
    """Return the set of (id, draw) already written. Drops one torn final line
    (a job killed mid-write); refuses files from a different model."""
    if not Path(path).exists():
        return set()
    lines = open(path, encoding="utf-8").read().split("\n")
    lines = [l for l in lines if l.strip()]
    recs, torn = [], False
    for i, l in enumerate(lines):
        try:
            recs.append(json.loads(l))
        except json.JSONDecodeError:
            if i == len(lines) - 1:
                torn = True
            else:
                raise ValueError(f"{path}: corrupt line {i + 1} (not the last line)")
    for r in recs:
        if r["model"] != model:
            raise ValueError(f"{path} holds traces from {r['model']!r}, not {model!r}; use a different --out")
    if torn:
        print("warning: dropped a torn final line from", path)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for r in recs:
                f.write(json.dumps(r) + "\n")
    keys = [(r["id"], r["draw"]) for r in recs]
    if len(keys) != len(set(keys)):
        raise ValueError(f"{path} contains duplicate (id, draw) records")
    return set(keys)


# ---------- running ----------

def run(jobs, snaps, done, generator, out_path, model, model_commit=None, log=print):
    todo = [j for j in jobs if (j["id"], j["draw"]) not in done]
    log(f"{len(jobs)} planned, {len(jobs) - len(todo)} already done, {len(todo)} to generate")
    with open(out_path, "a", encoding="utf-8", newline="\n") as f:
        for i, j in enumerate(todo, 1):
            t0 = time.time()
            out = generator(snaps[j["id"]], j["seed"])
            rec = {"id": j["id"], "draw": j["draw"], "seed": j["seed"], "tier": j["tier"],
                   "model": model, "model_commit": model_commit,
                   "trace": out["stripped"], "trace_raw": out["raw"],
                   "truncated": out["truncated"], "n_tokens": out.get("n_tokens"),
                   "gen_seconds": round(time.time() - t0, 2)}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            os.fsync(f.fileno())
            log(f"[{i}/{len(todo)}] {j['id']} draw {j['draw']} seed {j['seed']} "
                f"truncated={rec['truncated']} ({rec['gen_seconds']}s)")


# ---------- the real model (imported only when actually generating) ----------

def make_real_generator(model_name, dtype, replay_path, max_think_tokens):
    sys.path.insert(0, str(HERE / "vendor"))
    import common  # vendored copy of Prem's rq4/common.py

    replay = common.load_replay(replay_path)
    names = common.tool_names(replay)
    tok, model = common.load_model(model_name, dtype)
    commit = getattr(model.config, "_commit_hash", None)

    def generator(snap, seed):
        prompt = common.render(tok, snap["system"], snap["messages"], replay["tools"], thinking=True) + "<think>\n"
        gen = common.generate(model, tok, prompt, max_think_tokens, sample=True, seed=seed, stop=STOP)
        raw = gen.split("</think>")[0].replace("<|im_end|>", "").strip()
        return {"stripped": common.strip_reasoning(raw, names, snap["gt_args"]), "raw": raw,
                "truncated": "</think>" not in gen,
                "n_tokens": len(tok(raw, add_special_tokens=False)["input_ids"])}

    return generator, commit


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--points", default=str(HERE / "points.json"))
    ap.add_argument("--snapshots", default=str(HERE / "inputs" / "snapshots.jsonl"))
    ap.add_argument("--replay", default=str(HERE / "vendor" / "airline_replay.json"))
    ap.add_argument("--out", default=str(HERE / "traces.jsonl"))
    ap.add_argument("--tiers", nargs="+", default=DEFAULT_TIERS)
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--base-seed", type=int, default=20000)
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--max-think-tokens", type=int, default=1536)
    ap.add_argument("--limit-points", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    try:
        points = load_points(args.points)
        snaps = load_snapshots(args.snapshots)
        missing = [p["id"] for p in points if p["id"] not in snaps]
        if missing:
            raise ValueError(f"points not found in snapshots file: {missing}")
        jobs = make_plan(points, args.tiers, args.n, args.base_seed, args.limit_points)
        done = load_done(args.out, args.model)
    except (ValueError, OSError, KeyError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    todo = [j for j in jobs if (j["id"], j["draw"]) not in done]
    if args.dry_run:
        print(f"tiers={args.tiers} n={args.n}: {len(jobs)} traces planned, "
              f"{len(jobs) - len(todo)} done, {len(todo)} remaining")
        for j in todo[:5]:
            print("  next:", j)
        return 0

    generator, commit = make_real_generator(args.model, args.dtype, args.replay, args.max_think_tokens)
    run(jobs, snaps, done, generator, args.out, args.model, commit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
