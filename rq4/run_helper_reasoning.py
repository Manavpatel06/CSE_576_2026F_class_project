"""Follow-up to RQ4: does the helper act *through* the reasoning?

In run_rq4.py the reasoning R was written without the helper, and the helper was
added only at the decision. In deployed IRMA the agent sees the helper before it
thinks. So for each snapshot (same A and B as the main run) this script generates:

  R2    a fresh reasoning sample, no helper            (sampling-noise control)
  R_H   reasoning written while the correct helper H is visible
  R_Hw  reasoning written while the wrong helper (suggesting B) is visible

then scores the conditions in common.FOLLOWUP_CONDITIONS. Comparing ctx+H+R_H
with ctx+H+R and ctx+R2 shows whether the helper changes the decision by changing
what the model reasons. ctx+R_H (helper removed at the decision) shows whether
that effect is carried by the reasoning text itself.

Needs rq4/data/snapshots.jsonl and rq4/results/rq4_scores.csv from the main run.
Writes rq4/data/snapshots_helper.jsonl (resumable) and rq4/results/rq4b_scores.csv.
"""

import argparse
import csv
import json
import math
import time

from common import (
    FOLLOWUP_CONDITIONS, FOLLOWUP_SNAPSHOTS_PATH, REPLAY_PATH, RESULTS_DIR, SNAPSHOTS_PATH,
    ToolScorer, assistant_prefix, chat_format, clean_think, count_tokens, generate, kl, load_model,
    load_replay, make_helper, render, strip_reasoning, tool_names, with_helper,
)


def think(model, tok, system, msgs, tools, names, gt_args, max_tokens, seed):
    prompt = render(tok, system, msgs, tools, thinking=True) + chat_format(tok).think_open
    gen = generate(model, tok, prompt, max_tokens, sample=True, seed=seed,
                   stop=["</think>", "<|im_end|>"])
    raw, truncated = clean_think(gen, tok)
    return strip_reasoning(raw, names, gt_args), raw, truncated


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    ap.add_argument("--snapshots", default=str(SNAPSHOTS_PATH))
    ap.add_argument("--main-scores", default=str(RESULTS_DIR / "rq4_scores.csv"))
    ap.add_argument("--out-snapshots", default=str(FOLLOWUP_SNAPSHOTS_PATH))
    ap.add_argument("--out", default=str(RESULTS_DIR / "rq4b_scores.csv"))
    ap.add_argument("--max-think-tokens", type=int, default=1536)
    ap.add_argument("--seed", type=int, default=1000)
    args = ap.parse_args()

    replay = load_replay(args.replay)
    names = tool_names(replay)
    snaps = [json.loads(line) for line in open(args.snapshots) if line.strip()]
    main_rows = list(csv.DictReader(open(args.main_scores)))
    B_of = {r["snapshot"]: r["wrong_tool"] for r in main_rows if r["condition"] == "ctx+R"}
    own_ok = {r["snapshot"]: r["own_reasoning_correct"] == "True"
              for r in main_rows if r["condition"] == "ctx+R"}
    snaps = [s for s in snaps if s["id"] in B_of]

    done = {}
    try:
        done = {json.loads(line)["id"]: json.loads(line)
                for line in open(args.out_snapshots) if line.strip()}
    except FileNotFoundError:
        pass
    print(f"{len(snaps)} snapshots, reasoning already generated for {len(done)}")

    tok, model = load_model(args.model, args.dtype)

    # 1) generate the three new reasoning traces per snapshot (resumable)
    with open(args.out_snapshots, "a") as fout:
        for i, s in enumerate(snaps, 1):
            if s["id"] in done:
                continue
            t0 = time.time()
            A, B, msgs = s["gt_tool"], B_of[s["id"]], s["messages"]
            H, Hw = make_helper(msgs, A, replay), make_helper(msgs, B, replay)
            rec = {"id": s["id"], "gt_tool": A, "wrong_tool": B}
            for key, ctx, off in [("R2", msgs, 0), ("R_H", with_helper(msgs, H), 1),
                                  ("R_Hw", with_helper(msgs, Hw), 2)]:
                clean, raw, trunc = think(model, tok, s["system"], ctx, replay["tools"], names,
                                          s["gt_args"], args.max_think_tokens,
                                          args.seed + 3 * i + off)
                rec[key], rec[key + "_raw"], rec[key + "_truncated"] = clean, raw, trunc
            fout.write(json.dumps(rec) + "\n")
            fout.flush()
            done[s["id"]] = rec
            print(f"[gen {i}/{len(snaps)}] {s['id']} A={A} B={B} ({time.time() - t0:.0f}s)")

    # 2) score
    fmt = chat_format(tok)
    scorer = ToolScorer(model, tok, names, fmt)
    rows = []
    for i, s in enumerate(snaps, 1):
        t0 = time.time()
        A, B, msgs, g = s["gt_tool"], B_of[s["id"]], s["messages"], done[s["id"]]
        blocks = {"H": make_helper(msgs, A, replay), "Hwrong": make_helper(msgs, B, replay),
                  "R2": g["R2"], "R_H": g["R_H"], "R_Hw": g["R_Hw"]}

        def score(helper, thought):
            base = render(tok, s["system"], with_helper(msgs, helper), replay["tools"], thinking=True)
            return scorer.score(assistant_prefix(base, thought, fmt))

        ctx = score(None, "")
        for cname, hkey, rkey, _ in FOLLOWUP_CONDITIONS:
            d = score(blocks[hkey] if hkey else None, blocks[rkey])
            top = max(d, key=d.get)
            rows.append({
                "snapshot": s["id"], "task_id": s["task_id"], "condition": cname,
                "gt_tool": A, "gt_tool_type": s["gt_tool_type"], "wrong_tool": B,
                "p_gt": math.exp(d[A]), "p_wrong": math.exp(d[B]),
                "s_gt_minus_wrong": d[A] - d[B],
                "top_tool": top, "top_is_gt": top == A, "top_is_wrong": top == B,
                "kl_vs_ctx": kl(d, ctx), "kl_vs_ctxR": float("nan"),
                "own_reasoning_correct": own_ok[s["id"]],
                "truncated": bool(g.get(rkey + "_truncated", False)),
                "helper_tokens": count_tokens(tok, blocks["H"]),
                "reasoning_tokens": count_tokens(tok, blocks[rkey]),
            })
        print(f"[score {i}/{len(snaps)}] {s['id']} ({time.time() - t0:.0f}s)")

    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {args.out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
