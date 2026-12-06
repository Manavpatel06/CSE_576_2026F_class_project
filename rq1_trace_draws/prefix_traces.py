"""Reasoning-prefix experiment: when, inside a reasoning trace, is the next-tool decision formed?

For every sampled trace in traces.jsonl (truncated traces skipped by default), keep only the first
--fracs of it (cut back to a sentence boundary), prefill that partial reasoning exactly like
score_traces.py does, and record log P(tool) over the 14 airline tools. Nothing is generated and
nothing is injected: the only change from score_traces.py is that the trace is cut short.
frac 0.0 is the empty-reasoning (ctx) condition and frac 1.0 the full trace; 1.0 is re-scored by
default as a check against scores.jsonl.

Output prefix_scores.jsonl, one line per (id, draw, frac); resumable like the other scripts.

  python prefix_traces.py --dry-run          # plan only, no model
  python prefix_traces.py                    # GPU: score everything
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

from score_traces import load_jsonl, load_snapshots, summarize

HERE = Path(__file__).resolve().parent
DEFAULT_FRACS = [0.25, 0.5, 0.75, 1.0]
_SENT_END = re.compile(r"[.!?][\"')\]]*\s+|\n+")


def cut_prefix(text, frac):
    """First `frac` of `text` by characters, moved back to the last sentence (or line) end,
    or else to the last word boundary. frac 0 -> "", frac 1 -> the whole text."""
    text = text.strip()
    if frac <= 0 or not text:
        return ""
    if frac >= 1:
        return text
    limit = int(len(text) * frac)
    ends = [m.end() for m in _SENT_END.finditer(text) if m.end() <= limit]
    if ends:
        return text[:ends[-1]].strip()
    space = text.rfind(" ", 0, limit)
    return text[:space].strip() if space > 0 else ""


def plan(traces, fracs, include_truncated=False):
    jobs = []
    for t in sorted(traces, key=lambda t: (t["id"], t["draw"])):
        if t.get("truncated") and not include_truncated:
            continue
        for f in fracs:
            p = cut_prefix(t["trace"], f)
            jobs.append({"id": t["id"], "draw": t["draw"], "frac": f, "text": p,
                         "chars": len(p), "chars_full": len(t["trace"].strip())})
    return jobs


def load_done(path, model):
    keys = set()
    for r in load_jsonl(path):
        if r["model"] != model:
            raise ValueError(f"{path} holds scores from {r['model']!r}, not {model!r}; use a different --out")
        keys.add((r["id"], r["draw"], r["frac"]))
    return keys


def run(jobs, snaps, done, score_fn, out_path, model, log=print):
    todo = [j for j in jobs if (j["id"], j["draw"], j["frac"]) not in done]
    log(f"{len(jobs)} planned, {len(jobs) - len(todo)} already done, {len(todo)} to score")
    with open(out_path, "a", encoding="utf-8", newline="\n") as f:
        for i, j in enumerate(todo, 1):
            s = snaps[j["id"]]
            rec = {"id": j["id"], "draw": j["draw"], "frac": j["frac"], "chars": j["chars"],
                   "chars_full": j["chars_full"], "model": model, "gt_tool": s["gt_tool"],
                   **summarize(score_fn(s, j["text"]), s["gt_tool"])}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            os.fsync(f.fileno())
            if i % 20 == 0 or i == len(todo):
                log(f"[{i}/{len(todo)}] {j['id']} draw {j['draw']} frac {j['frac']} top={rec['top_tool']}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshots", default=str(HERE / "inputs" / "snapshots.jsonl"))
    ap.add_argument("--traces", default=str(HERE / "traces.jsonl"))
    ap.add_argument("--replay", default=str(HERE / "vendor" / "airline_replay.json"))
    ap.add_argument("--out", default=str(HERE / "prefix_scores.jsonl"))
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--fracs", type=float, nargs="+", default=DEFAULT_FRACS)
    ap.add_argument("--include-truncated", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    try:
        snaps = load_snapshots(args.snapshots)
        traces = load_jsonl(args.traces)
        for t in traces:
            if t["model"] != args.model:
                raise ValueError(f"{args.traces} has traces from {t['model']!r}, not {args.model!r}")
        jobs = plan(traces, args.fracs, args.include_truncated)
        done = load_done(args.out, args.model)
    except (ValueError, OSError, KeyError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    todo = [j for j in jobs if (j["id"], j["draw"], j["frac"]) not in done]
    if args.dry_run:
        n_tr = len({(j["id"], j["draw"]) for j in jobs})
        print(f"{n_tr} traces x {len(args.fracs)} fracs = {len(jobs)} scoring jobs, "
              f"{len(jobs) - len(todo)} done, {len(todo)} to go")
        j = next((j for j in jobs if j["frac"] == 0.5), None)
        if j:
            print(f"example 50% cut of {j['id']} draw {j['draw']} ({j['chars']}/{j['chars_full']} chars):\n"
                  f"  ...{j['text'][-160:]!r}")
        return 0

    from score_traces import make_real_scorer
    try:
        score_fn = make_real_scorer(args.model, args.dtype, args.replay, nocache=False)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    run(jobs, snaps, done, score_fn, args.out, args.model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
