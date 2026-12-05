"""Let another model write its own reasoning at the same decision points.

The decision-point contexts (opening message, earlier tool calls with their real
outputs, confirmations) come from data/snapshots.jsonl, built once with Qwen3-14B,
so every model is tested on exactly the same conversations. Only the reasoning R
is new: the model under test writes its own <think> block at each point, with its
own chat format and sampling settings (common.MODEL_PRESETS), and tool names and
ground-truth argument values are stripped from it as before.

Writes data/snapshots_<tag>.jsonl (see common.model_paths). Re-running skips the
points already written, so a job that hits the time limit can just be resubmitted.

  python own_reasoning.py --model Qwen/Qwen3.6-27B
  python own_reasoning.py --model microsoft/Phi-4-reasoning
  python own_reasoning.py --model openai/gpt-oss-20b      # reasoning = its analysis channel
"""

import argparse
import json
import time

from common import (
    REPLAY_PATH, SNAPSHOTS_PATH, chat_format, check_template, clean_think, count_tokens,
    generate, load_model, load_replay, model_paths, preset, strip_reasoning, tool_names,
)

CONTEXT_KEYS = ["id", "task_id", "k", "gt_tool", "gt_tool_type", "gt_args", "opening", "system", "messages"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    ap.add_argument("--contexts", default=str(SNAPSHOTS_PATH),
                    help="decision points to reuse (default: the Qwen3-14B snapshots)")
    ap.add_argument("--out", default=None, help="default: data/snapshots_<tag>.jsonl")
    ap.add_argument("--max-think-tokens", type=int, default=None, help="default: model preset")
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--top-p", type=float, default=None)
    ap.add_argument("--top-k", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=None, help="only the first N points (for a quick test)")
    args = ap.parse_args()

    p = preset(args.model)
    sampling = dict(p["sampling"])
    for key, val in [("temperature", args.temperature), ("top_p", args.top_p), ("top_k", args.top_k)]:
        if val is not None:
            sampling[key] = val
    max_think = args.max_think_tokens or p["max_think_tokens"]
    out = args.out or str(model_paths(args.model)[0])

    replay = load_replay(args.replay)
    names = tool_names(replay)
    contexts = [json.loads(line) for line in open(args.contexts) if line.strip()]
    if args.limit:
        contexts = contexts[: args.limit]
    done = set()
    try:
        done = {json.loads(line)["id"] for line in open(out) if line.strip()}
    except FileNotFoundError:
        pass
    todo = [(n, c) for n, c in enumerate(contexts) if c["id"] not in done]
    print(f"{args.model}: {len(contexts)} decision points, {len(done)} done, {len(todo)} to write -> {out}")
    print(f"sampling {sampling}, max {max_think} reasoning tokens")
    if not todo:
        return

    tok, model = load_model(args.model, args.dtype)
    fmt = chat_format(tok)
    print("chat format:", fmt.describe())
    for note in check_template(tok):
        print("NOTE chat template:", note)

    with open(out, "a") as fout:
        for i, (n, c) in enumerate(todo, 1):
            t0 = time.time()
            prompt = fmt.render(c["system"], c["messages"], replay["tools"], thinking=True) + fmt.think_open
            gen = generate(model, tok, prompt, max_think, sample=True, seed=args.seed + n,
                           stop=fmt.think_stops, sampling=sampling)
            raw, truncated = clean_think(gen, tok, fmt.think_stops)
            rec = {k: c[k] for k in CONTEXT_KEYS}
            rec.update({
                "model": args.model,
                "reasoning_raw": raw,
                "reasoning": strip_reasoning(raw, names, c["gt_args"]),
                "truncated": truncated,
                "think_tokens": count_tokens(tok, raw),
                "sampling": sampling,
                "seed": args.seed + n,
            })
            fout.write(json.dumps(rec) + "\n")
            fout.flush()
            print(f"[{i}/{len(todo)}] {c['id']} gt={c['gt_tool']} tokens={rec['think_tokens']} "
                  f"truncated={truncated} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
