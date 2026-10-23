"""Score every RQ4 condition at every snapshot.

For each snapshot with ground-truth tool A:
  R      = model's own reasoning (tool names / args stripped)
  B      = most likely wrong tool under ctx+R (the most plausible alternative)
  H      = IRMA-style helper suggesting A;  Hwrong = same helper built for B
  RtoB   = R with its last sentence replaced by "So the next step is to <B action>."
  Fill   = neutral text with the same token length as H
Then P(tool) is read under each condition in common.CONDITIONS.

Writes:
  rq4/results/rq4_scores.csv   one row per (snapshot, condition)
  rq4/results/rq4_dists.jsonl  full tool distributions
  rq4/results/rq4_examples.md  the actual blocks for two snapshots (for the report)
"""

import argparse
import csv
import json
import math
import time

from common import (
    CONDITIONS, REPLAY_PATH, RESULTS_DIR, SNAPSHOTS_PATH, ToolScorer, action_phrase,
    assistant_prefix, count_tokens, kl, load_model, load_replay, make_filler, make_helper,
    redirect_reasoning, render, tool_names, with_helper,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    ap.add_argument("--snapshots", default=str(SNAPSHOTS_PATH))
    ap.add_argument("--out-dir", default=str(RESULTS_DIR))
    ap.add_argument("--drop-truncated", action="store_true",
                    help="skip snapshots whose reasoning hit the token limit")
    ap.add_argument("--verify", action="store_true",
                    help="check the cached scorer against a full forward pass on the first snapshot")
    args = ap.parse_args()

    replay = load_replay(args.replay)
    names = tool_names(replay)
    snaps = [json.loads(line) for line in open(args.snapshots) if line.strip()]
    if args.drop_truncated:
        snaps = [s for s in snaps if not s["truncated"]]
    print(f"{len(snaps)} snapshots")

    tok, model = load_model(args.model, args.dtype)
    scorer = ToolScorer(model, tok, names)
    out = __import__("pathlib").Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    rows, examples = [], []
    fdist = open(out / "rq4_dists.jsonl", "w")
    for i, s in enumerate(snaps, 1):
        t0 = time.time()
        A, R, msgs = s["gt_tool"], s["reasoning"], s["messages"]

        def score(helper, think):
            base = render(tok, s["system"], with_helper(msgs, helper), replay["tools"], thinking=True)
            return scorer.score(assistant_prefix(base, think))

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

        if args.verify and i == 1:
            base = render(tok, s["system"], msgs, replay["tools"], thinking=True)
            p = assistant_prefix(base, R)
            fast, slow = scorer.score(p), scorer.score_nocache(p)
            diff = max(abs(fast[n] - slow[n]) for n in names)
            print(f"verify: max |cached - full| log-prob diff = {diff:.4f}")
            if diff > 0.05:
                print("WARNING: cached scoring disagrees with full forward pass")

        dists = {}
        for cname, hkey, rkey, _ in CONDITIONS:
            if cname == "ctx+R":
                dists[cname] = base_R
                continue
            dists[cname] = score(blocks.get(hkey) if hkey else None, blocks[rkey] if rkey else "")

        for cname, *_ in CONDITIONS:
            d = dists[cname]
            top = max(d, key=d.get)
            rows.append({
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
        fdist.write(json.dumps({"snapshot": s["id"], "gt_tool": A, "wrong_tool": B,
                                "dists": {c: {n: math.exp(v) for n, v in d.items()}
                                          for c, d in dists.items()}}) + "\n")
        fdist.flush()
        if len(examples) < 2:
            examples.append((s, A, B, blocks))
        print(f"[{i}/{len(snaps)}] {s['id']} A={A} B={B} "
              f"p_gt: ctx={math.exp(dists['ctx'][A]):.2f} ctx+R={math.exp(base_R[A]):.2f} "
              f"ctx+H={math.exp(dists['ctx+H'][A]):.2f} ({time.time() - t0:.0f}s)")
    fdist.close()

    with open(out / "rq4_scores.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    with open(out / "rq4_examples.md", "w") as f:
        f.write("# RQ4 example inputs\n\n")
        for s, A, B, blocks in examples:
            f.write(f"## Snapshot {s['id']} (ground truth: {A}, alternative: {B})\n\n")
            f.write(f"**Opening message:** {s['opening']}\n\n")
            for k in ["R", "RtoB", "H", "Hwrong"]:
                f.write(f"### {k}\n\n```\n{blocks[k]}\n```\n\n")
    print(f"Wrote {out / 'rq4_scores.csv'} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
