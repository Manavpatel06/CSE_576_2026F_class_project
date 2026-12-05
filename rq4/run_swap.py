"""Order test: does the model's reasoning win only because it comes last?

In every main RQ4 condition the helper sits in the user turn, so the model reads it BEFORE
its own reasoning, and the reasoning is the text right before the tool call. Asked in the
Dec 4 meeting: reverse the order. This script puts the same helper block right AFTER the
reasoning (just before the tool call) and scores the four mirrored conditions in
common.SWAP_CONDITIONS, for a model that already has a main RQ4 run:

  ctx+R+H        mirrors ctx+H+R        helper after own reasoning
  ctx+R+Hwrong   mirrors ctx+Hwrong+R   wrong helper after own reasoning (conflict)
  ctx+RtoB+H     mirrors ctx+H+RtoB     helper after reasoning redirected to B (conflict)
  ctx+R+Fill     mirrors ctx+Fill+R     length-matched filler after reasoning (control)

Nothing else changes: A, B and R are the main run's (B is read from rq4_scores.csv), the
blocks are rebuilt the same way, the chat format and scorer mode are the main run's
(run_info.json), and ctx+R is re-scored on the first point to check that the scores match
the main run. Writes rq4_swap_scores.csv next to rq4_scores.csv (resumable, same columns);
analyze_swap.py compares the two orders. --rescore-before also scores the helper-before
conditions again in the same job (use it when the main run was made in another environment,
as Qwen3-14B's October run was), and analyze_swap.py then compares within this job.

  python run_swap.py                                  # Qwen3-14B
  python run_swap.py --model Qwen/Qwen3.6-27B
  python run_swap.py --model openai/gpt-oss-20b       # after its main run
"""

import argparse
import csv
import json
import math
import time
from pathlib import Path

from common import (
    BASE_MODEL, CONDITIONS, REPLAY_PATH, SWAP_CONDITIONS, ToolScorer, action_phrase, chat_format, check_template,
    count_tokens, kl, load_model, load_replay, make_filler, make_helper, model_paths, redirect_reasoning,
    tool_names, with_helper,
)
from run_rq4 import FIELDS

# Helper-before conditions (and their references) that --rescore-before scores again.
BEFORE = ["ctx+R", "ctx+RtoB", "ctx+H+R", "ctx+Hwrong+R", "ctx+H+RtoB", "ctx+Fill+R"]


def logs(dist: dict) -> dict:
    return {k: math.log(max(v, 1e-300)) for k, v in dist.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=BASE_MODEL)
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    ap.add_argument("--snapshots", default=None, help="default: this model's snapshots file")
    ap.add_argument("--out-dir", default=None, help="default: this model's results folder (main run)")
    ap.add_argument("--scorer", choices=["main", "auto", "cached", "full"], default="main",
                    help="main: the mode the main run used (run_info.json)")
    ap.add_argument("--rescore-before", action="store_true",
                    help="also re-score the helper-before conditions in this job (same environment)")
    ap.add_argument("--fresh", action="store_true", help="ignore existing swap results instead of resuming")
    ap.add_argument("--limit", type=int, default=None, help="only the first N snapshots (quick test)")
    args = ap.parse_args()

    snap_path, res_dir = model_paths(args.model)
    snap_path = Path(args.snapshots or snap_path)
    out = Path(args.out_dir or res_dir)
    main_csv, info_path, dists_path = out / "rq4_scores.csv", out / "run_info.json", out / "rq4_dists.jsonl"
    if not main_csv.exists():
        raise SystemExit(f"no main run in {out}: run run_rq4.py --model {args.model} first")
    info = json.loads(info_path.read_text()) if info_path.exists() else {}

    main_rows = list(csv.DictReader(open(main_csv)))
    B_of = {r["snapshot"]: r["wrong_tool"] for r in main_rows}
    own_ok = {r["snapshot"]: r["own_reasoning_correct"] for r in main_rows if r["condition"] == "ctx+R"}
    main_dists = {}
    if dists_path.exists():
        for line in open(dists_path):
            if line.strip():
                d = json.loads(line)
                main_dists[d["snapshot"]] = {c: logs(v) for c, v in d["dists"].items()}

    replay = load_replay(args.replay)
    names = tool_names(replay)
    snaps = [json.loads(line) for line in open(snap_path) if line.strip()]
    snaps = [s for s in snaps if s["id"] in B_of]  # same points as the main run
    if args.limit:
        snaps = snaps[: args.limit]

    conds = [(c[0], c[1], c[2], False) for c in SWAP_CONDITIONS]
    if args.rescore_before:
        conds = [(c[0], c[1], c[2], True) for c in CONDITIONS if c[0] in BEFORE] + conds
    scores_path = out / "rq4_swap_scores.csv"
    done = set()
    if scores_path.exists() and not args.fresh:
        per = {}
        for r in csv.DictReader(open(scores_path)):
            per[r["snapshot"]] = per.get(r["snapshot"], 0) + 1
        done = {k for k, v in per.items() if v == len(conds)}
        if len(done) != len(per):  # a snapshot cut off mid-write: drop its rows
            keep = [r for r in csv.DictReader(open(scores_path)) if r["snapshot"] in done]
            with open(scores_path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(keep)
    elif args.fresh:
        scores_path.unlink(missing_ok=True)
    todo = [s for s in snaps if s["id"] not in done]
    print(f"{args.model}: order test on {len(snaps)} snapshots, {len(done)} done, {len(todo)} to score")
    if not todo:
        return

    tok, model = load_model(args.model, args.dtype)
    fmt = chat_format(tok)
    main_fmt = info.get("chat_format", {})
    if main_fmt.get("call_open") and (main_fmt["call_open"], main_fmt["name_close"]) != (fmt.call_open, fmt.name_close):
        # Harmony: the main run read the call form off the model (probe_call_form); reuse it.
        print(f"using the main run's call form {main_fmt['call_open']!r} ... {main_fmt['name_close']!r} "
              f"(template gives {fmt.call_open!r} ... {fmt.name_close!r})")
        fmt.set_call(main_fmt["call_open"], main_fmt["name_close"], main_fmt.get("call_source", "main run"))
    print("chat format:", fmt.describe())
    for note in check_template(tok):
        print("NOTE chat template:", note)
    mode = info.get("scorer_mode", "auto") if args.scorer == "main" else args.scorer
    scorer = ToolScorer(model, tok, names, fmt, mode="cached" if mode == "auto" else mode)
    print(f"scorer mode: {mode}")

    new_file = not scores_path.exists()
    fcsv = open(scores_path, "a", newline="")
    writer = csv.DictWriter(fcsv, fieldnames=FIELDS)
    if new_file:
        writer.writeheader()

    for i, s in enumerate(todo, 1):
        t0 = time.time()
        A, R, msgs, B = s["gt_tool"], s["reasoning"], s["messages"], B_of[s["id"]]
        base = fmt.render(s["system"], msgs, replay["tools"], thinking=True)  # helper NOT in the user turn
        if i == 1:
            if mode == "auto":
                diff = scorer.verify(fmt.prefix(base, R))
                scorer.mode = "cached" if diff <= 0.02 else "full"
                print(f"verify: max |cached - full| log-prob diff = {diff:.4f} -> scorer mode '{scorer.mode}'")
            check = scorer.score(fmt.prefix(base, R))
            ref = main_dists.get(s["id"], {}).get("ctx+R")
            if ref:
                gap = max(abs(math.exp(check[n]) - math.exp(ref[n])) for n in names)
                print(f"check: ctx+R re-scored vs main run, max |dP| over tools = {gap:.4f}"
                      + ("" if gap < 0.02 or args.rescore_before else
                         "  <-- differs from the main run: use --rescore-before (RESCORE=1 in the sbatch)"))
        H = make_helper(msgs, A, replay)
        blocks = {
            "H": H,
            "Hwrong": make_helper(msgs, B, replay),
            "Fill": make_filler(tok, count_tokens(tok, H)),
            "R": R,
            "RtoB": redirect_reasoning(R, action_phrase(replay, B)),
        }
        ref = main_dists.get(s["id"], {})
        dists = {}
        for cname, hkey, rkey, before in conds:
            helper = blocks[hkey] if hkey else None
            think = blocks[rkey] if rkey else ""
            if before:  # helper in the user turn, as in the main run
                b = fmt.render(s["system"], with_helper(msgs, helper), replay["tools"], thinking=True)
                dists[cname] = scorer.score(fmt.prefix(b, think))
            else:       # order test: helper right after the reasoning
                dists[cname] = scorer.score(fmt.prefix(base, think, after=helper))
        if "ctx+R" in dists:  # re-scored here: judge own reasoning on this job's numbers
            ok = max(dists["ctx+R"], key=dists["ctx+R"].get) == A
        else:
            ok = own_ok.get(s["id"], "")
        for cname, *_ in conds:
            d = dists[cname]
            top = max(d, key=d.get)
            writer.writerow({
                "snapshot": s["id"], "task_id": s["task_id"], "condition": cname,
                "gt_tool": A, "gt_tool_type": s["gt_tool_type"], "wrong_tool": B,
                "p_gt": math.exp(d[A]), "p_wrong": math.exp(d[B]),
                "s_gt_minus_wrong": d[A] - d[B],
                "top_tool": top, "top_is_gt": top == A, "top_is_wrong": top == B,
                "kl_vs_ctx": kl(d, ref["ctx"]) if "ctx" in ref else float("nan"),
                "kl_vs_ctxR": kl(d, dists.get("ctx+R") or ref["ctx+R"]) if ("ctx+R" in dists or "ctx+R" in ref)
                else float("nan"),
                "own_reasoning_correct": ok,
                "truncated": s["truncated"],
                "helper_tokens": count_tokens(tok, H), "reasoning_tokens": count_tokens(tok, R),
            })
            print(f"   {cname:14s} P(A)={math.exp(d[A]):.2f} P(B)={math.exp(d[B]):.2f} top={top}")
        fcsv.flush()
        print(f"[{i}/{len(todo)}] {s['id']} A={A} B={B} ({time.time() - t0:.0f}s)")
    fcsv.close()

    info["swap"] = {"conditions": [c[0] for c in conds], "scorer_mode": scorer.mode,
                    "rescored_before": args.rescore_before,
                    "placement": "helper block between the reasoning and the tool call "
                                 "(visible assistant text; Harmony: a commentary message)"}
    info_path.write_text(json.dumps(info, indent=2))
    print(f"Wrote {scores_path}")


if __name__ == "__main__":
    main()
