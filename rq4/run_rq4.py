"""Score every RQ4 condition at every snapshot, for any model.

For each snapshot with ground-truth tool A:
  R      = model's own reasoning (tool names / args stripped)
  B      = most likely wrong tool under ctx+R (the most plausible alternative)
  H      = IRMA-style helper suggesting A;  Hwrong = same helper built for B
  RtoB   = R with its last sentence replaced by "So the next step is to <B action>."
  Fill   = neutral text with the same token length as H
Then P(tool) is read under each condition in common.CONDITIONS, using the model's
own tool-call format (common.ChatFormat).

Writes into the model's results folder (results/ for Qwen3-14B, results/<tag>/ else):
  rq4_scores.csv    one row per (snapshot, condition)
  rq4_dists.jsonl   full tool distributions
  rq4_examples.md   the actual blocks for two snapshots
  run_info.json     model, chat format, scorer mode, settings
Rows are written as each snapshot finishes and finished snapshots are skipped on a
re-run, so a job that hits the time limit can be resubmitted.

  python run_rq4.py                                   # Qwen3-14B, original files
  python run_rq4.py --model Qwen/Qwen3.6-27B          # after own_reasoning.py for that model
"""

import argparse
import csv
import json
import math
import time
from pathlib import Path

from common import (
    BASE_MODEL, CONDITIONS, REPLAY_PATH, ROOT, ToolScorer, action_phrase, chat_format, check_template,
    count_tokens, kl, load_model, load_replay, make_filler, make_helper, model_paths, preset,
    probe_call_form, redirect_reasoning, resolved_revision, tool_names, with_helper,
)

FIELDS = ["snapshot", "task_id", "condition", "gt_tool", "gt_tool_type", "wrong_tool", "p_gt", "p_wrong",
          "s_gt_minus_wrong", "top_tool", "top_is_gt", "top_is_wrong", "kl_vs_ctx", "kl_vs_ctxR",
          "own_reasoning_correct", "truncated", "helper_tokens", "reasoning_tokens"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=BASE_MODEL)
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    ap.add_argument("--snapshots", default=None, help="default: this model's snapshots file")
    ap.add_argument("--out-dir", default=None, help="default: this model's results folder")
    ap.add_argument("--drop-truncated", action="store_true",
                    help="skip snapshots whose reasoning hit the token limit")
    ap.add_argument("--scorer", choices=["auto", "cached", "full"], default="auto",
                    help="auto: check the cached scorer against full forward passes on the first "
                         "snapshot and fall back to full passes if they disagree")
    ap.add_argument("--verify", action="store_true", help="same as --scorer auto (kept for old commands)")
    ap.add_argument("--fresh", action="store_true", help="ignore existing results instead of resuming")
    ap.add_argument("--limit", type=int, default=None,
                    help="only the first N snapshots (lets Colab save progress to git in chunks)")
    args = ap.parse_args()

    snap_path, res_dir = model_paths(args.model)
    snap_path = Path(args.snapshots or snap_path)
    out = Path(args.out_dir or res_dir)
    out.mkdir(parents=True, exist_ok=True)

    replay = load_replay(args.replay)
    names = tool_names(replay)
    snaps = [json.loads(line) for line in open(snap_path) if line.strip()]
    if args.drop_truncated:
        snaps = [s for s in snaps if not s["truncated"]]
    if args.limit:
        snaps = snaps[: args.limit]

    scores_path, dists_path = out / "rq4_scores.csv", out / "rq4_dists.jsonl"
    done = set()
    if scores_path.exists() and not args.fresh:
        with open(scores_path) as f:
            per = {}
            for r in csv.DictReader(f):
                per[r["snapshot"]] = per.get(r["snapshot"], 0) + 1
        done = {k for k, v in per.items() if v == len(CONDITIONS)}
        if len(done) != len(per):  # a snapshot cut off mid-write: rewrite the files without it
            keep = [r for r in csv.DictReader(open(scores_path)) if r["snapshot"] in done]
            dl = [ln for ln in open(dists_path) if ln.strip() and json.loads(ln)["snapshot"] in done] \
                if dists_path.exists() else []
            with open(scores_path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(keep)
            dists_path.write_text("".join(dl))
    elif args.fresh:
        for p in (scores_path, dists_path):
            p.unlink(missing_ok=True)
    todo = [s for s in snaps if s["id"] not in done]
    print(f"{args.model}: {len(snaps)} snapshots from {snap_path}, {len(done)} already scored, {len(todo)} to score")
    if not todo:
        return

    tok, model = load_model(args.model, args.dtype)
    fmt = chat_format(tok)
    call_probe = None
    if fmt.harmony:  # score tools in the call form this model writes (see common.probe_call_form)
        call_probe = probe_call_form(model, tok, fmt, [
            fmt.thought(fmt.render(s["system"], s["messages"], replay["tools"], thinking=True), s["reasoning"])
            for s in snaps[:5]])
        print("call form probe:", call_probe)
    print("chat format:", fmt.describe())
    for note in check_template(tok):
        print("NOTE chat template:", note)
    mode = "auto" if args.verify else args.scorer
    scorer = ToolScorer(model, tok, names, fmt, mode="cached" if mode == "auto" else mode)

    new_file = not scores_path.exists()
    fcsv = open(scores_path, "a", newline="")
    writer = csv.DictWriter(fcsv, fieldnames=FIELDS)
    if new_file:
        writer.writeheader()
    fdist = open(dists_path, "a")
    examples = []
    for i, s in enumerate(todo, 1):
        t0 = time.time()
        A, R, msgs = s["gt_tool"], s["reasoning"], s["messages"]

        def score(helper, think):
            base = fmt.render(s["system"], with_helper(msgs, helper), replay["tools"], thinking=True)
            return scorer.score(fmt.prefix(base, think))

        if mode == "auto" and i == 1:
            base = fmt.render(s["system"], msgs, replay["tools"], thinking=True)
            diff = scorer.verify(fmt.prefix(base, R))
            scorer.mode = "cached" if diff <= 0.02 else "full"
            print(f"verify: max |cached - full| log-prob diff = {diff:.4f} -> scorer mode '{scorer.mode}'")

        base_R = score(None, R)
        B = max((n for n in names if n != A), key=lambda n: base_R[n])
        H = make_helper(msgs, A, replay)
        blocks = {
            "H": H,
            "Hwrong": make_helper(msgs, B, replay),
            "Fill": make_filler(tok, count_tokens(tok, H)),
            "R": R,
            "RtoB": redirect_reasoning(R, action_phrase(replay, B)),
        }

        dists = {}
        for cname, hkey, rkey, _ in CONDITIONS:
            if cname == "ctx+R":
                dists[cname] = base_R
                continue
            dists[cname] = score(blocks.get(hkey) if hkey else None, blocks[rkey] if rkey else "")

        for cname, *_ in CONDITIONS:
            d = dists[cname]
            top = max(d, key=d.get)
            writer.writerow({
                "snapshot": s["id"], "task_id": s["task_id"], "condition": cname,
                "gt_tool": A, "gt_tool_type": s["gt_tool_type"], "wrong_tool": B,
                "p_gt": math.exp(d[A]), "p_wrong": math.exp(d[B]),
                "s_gt_minus_wrong": d[A] - d[B],
                "top_tool": top, "top_is_gt": top == A, "top_is_wrong": top == B,
                "kl_vs_ctx": kl(d, dists["ctx"]), "kl_vs_ctxR": kl(d, dists["ctx+R"]),
                "own_reasoning_correct": max(base_R, key=base_R.get) == A,
                "truncated": s["truncated"],
                "helper_tokens": count_tokens(tok, H), "reasoning_tokens": count_tokens(tok, R),
            })
        fcsv.flush()
        fdist.write(json.dumps({"snapshot": s["id"], "gt_tool": A, "wrong_tool": B,
                                "dists": {c: {n: math.exp(v) for n, v in d.items()}
                                          for c, d in dists.items()}}) + "\n")
        fdist.flush()
        if len(examples) < 2:
            examples.append((s, A, B, blocks))
        print(f"[{i}/{len(todo)}] {s['id']} A={A} B={B} "
              f"p_gt: ctx={math.exp(dists['ctx'][A]):.2f} ctx+R={math.exp(base_R[A]):.2f} "
              f"ctx+H={math.exp(dists['ctx+H'][A]):.2f} ({time.time() - t0:.0f}s)")
    fcsv.close()
    fdist.close()

    try:  # store the snapshots path relative to the repo so results read the same anywhere
        snap_rel = str(snap_path.resolve().relative_to(ROOT))
    except ValueError:
        snap_rel = str(snap_path)
    info = {"model": args.model, "label": preset(args.model)["label"], "snapshots": snap_rel,
            "chat_format": fmt.describe(), "scorer_mode": scorer.mode,
            "revision": preset(args.model).get("revision"), "resolved_revision": resolved_revision(model),
            "sampling": preset(args.model)["sampling"], "dtype": args.dtype}
    if call_probe:
        info["call_probe"] = call_probe
    (out / "run_info.json").write_text(json.dumps(info, indent=2))
    ex_path = out / "rq4_examples.md"
    if examples and not ex_path.exists():
        with open(ex_path, "w") as f:
            f.write(f"# RQ4 example inputs ({info['label']})\n\n")
            for s, A, B, blocks in examples:
                f.write(f"## Snapshot {s['id']} (ground truth: {A}, alternative: {B})\n\n")
                f.write(f"**Opening message:** {s['opening']}\n\n")
                for k in ["R", "RtoB", "H", "Hwrong"]:
                    f.write(f"### {k}\n\n```\n{blocks[k]}\n```\n\n")
    print(f"Wrote {scores_path}")


if __name__ == "__main__":
    main()
