"""Freeze decision points and record the model's own reasoning at each one.

For each selected (task, ground-truth action k):
  1. The model writes the customer's opening message from the task scenario
     (non-thinking mode, greedy), or a template is used with --opening template.
  2. The conversation is rebuilt up to action k with real tool outputs from
     airline_replay.json (write actions get an agent confirmation + "yes").
  3. The model generates its own <think> block at that point (thinking mode,
     Qwen3's recommended sampling), stopped at </think>.
  4. Tool names and ground-truth argument values are stripped from the
     reasoning, per the mentor's instruction.

Writes rq4/data/snapshots.jsonl (one JSON object per decision point). Re-running
skips snapshots already in the file, so an interrupted job can resume.
"""

import argparse
import json
import time

from common import (
    REPLAY_PATH, SNAPSHOTS_PATH, build_context, check_template, generate, load_model,
    load_replay, opening_prompt, render, select_points, strip_reasoning, system_prompt,
    template_opening, tool_names,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    ap.add_argument("--out", default=str(SNAPSHOTS_PATH))
    ap.add_argument("--max-snapshots", type=int, default=30)
    ap.add_argument("--per-task", type=int, default=2, help="max decision points per task")
    ap.add_argument("--max-think-tokens", type=int, default=1536)
    ap.add_argument("--opening", choices=["model", "template"], default="model")
    ap.add_argument("--strict-irma", action="store_true",
                    help="tell the agent to only pick tools from <tool_suggested> (IRMA/FACT style)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    replay = load_replay(args.replay)
    names = tool_names(replay)
    tasks = {t["task_id"]: t for t in replay["tasks"]}
    system = system_prompt(replay, strict=args.strict_irma)
    points = select_points(replay, args.max_snapshots, args.per_task, args.seed)

    done = set()
    try:
        with open(args.out) as f:
            done = {json.loads(line)["id"] for line in f if line.strip()}
    except FileNotFoundError:
        pass
    todo = [(t, k) for t, k in points if f"t{t}_a{k}" not in done]
    print(f"{len(points)} decision points selected, {len(done)} already done, {len(todo)} to build")
    if not todo:
        return

    tok, model = load_model(args.model, args.dtype)
    for p in check_template(tok):
        print("WARNING chat template:", p)

    openings = {}
    with open(args.out, "a") as fout:
        for n, (tid, k) in enumerate(todo, 1):
            t0 = time.time()
            task = tasks[tid]
            if tid not in openings:
                if args.opening == "model":
                    prompt = render(tok, "You are a helpful assistant.",
                                    [{"role": "user", "content": opening_prompt(task)}],
                                    tools=None, thinking=False)
                    text = generate(model, tok, prompt, 120, sample=False, seed=args.seed,
                                    stop=["<|im_end|>"]).replace("<|im_end|>", "").strip().strip('"')
                    openings[tid] = text or template_opening(task)
                else:
                    openings[tid] = template_opening(task)
            action = task["actions"][k]
            msgs = build_context(task, k, openings[tid])

            prompt = render(tok, system, msgs, replay["tools"], thinking=True) + "<think>\n"
            gen = generate(model, tok, prompt, args.max_think_tokens, sample=True,
                           seed=args.seed + n, stop=["</think>", "<|im_end|>"])
            truncated = "</think>" not in gen
            raw = gen.split("</think>")[0].replace("<|im_end|>", "").strip()
            rec = {
                "id": f"t{tid}_a{k}",
                "task_id": tid,
                "k": k,
                "gt_tool": action["name"],
                "gt_tool_type": action["tool_type"],
                "gt_args": action["arguments"],
                "opening": openings[tid],
                "system": system,
                "messages": msgs,
                "reasoning_raw": raw,
                "reasoning": strip_reasoning(raw, names, action["arguments"]),
                "truncated": truncated,
            }
            fout.write(json.dumps(rec) + "\n")
            fout.flush()
            print(f"[{n}/{len(todo)}] {rec['id']} gt={rec['gt_tool']} "
                  f"think_chars={len(raw)} truncated={truncated} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
