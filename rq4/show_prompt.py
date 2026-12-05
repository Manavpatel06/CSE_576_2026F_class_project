"""Print exactly what a model is scored on at one decision point (tokenizer only, no GPU).

Run this on a Sol login node after downloading a model, before submitting the GPU job:
it shows the chat format detected from the model's template and the end of the
prefilled prompt, so a wrong tool-call format is caught in seconds instead of after
an hour on the GPU.

  python show_prompt.py --model Qwen/Qwen3.6-27B
  python show_prompt.py --model microsoft/Phi-4-reasoning --snapshot t7_a1 --condition ctx+H+R
  python show_prompt.py --model openai/gpt-oss-20b --condition ctx+R+H     # order test: helper last
"""

import argparse
import json

from common import (
    CONDITIONS, REPLAY_PATH, SNAPSHOTS_PATH, SWAP_CONDITIONS, chat_format, check_template, load_replay,
    make_helper, preset, tool_names, with_helper,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--snapshot", default=None, help="decision point id (default: the first one)")
    ap.add_argument("--condition", default="ctx+H+R", choices=[c[0] for c in CONDITIONS + SWAP_CONDITIONS])
    ap.add_argument("--tail", type=int, default=1500, help="characters of the prompt end to print")
    args = ap.parse_args()

    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.model, revision=preset(args.model).get("revision"))
    replay = load_replay(REPLAY_PATH)
    snaps = [json.loads(x) for x in open(SNAPSHOTS_PATH) if x.strip()]
    s = next(x for x in snaps if x["id"] == args.snapshot) if args.snapshot else snaps[0]
    fmt = chat_format(tok)

    print("== chat format detected from the template")
    for k, v in fmt.describe().items():
        print(f"  {k:13s} {v!r}")
    for note in check_template(tok):
        print("  NOTE:", note)

    cond = next(c for c in CONDITIONS + SWAP_CONDITIONS if c[0] == args.condition)
    helper = make_helper(s["messages"], s["gt_tool"], replay) if cond[1] == "H" else None
    think = s["reasoning"] if cond[2] == "R" else ""
    last = cond in SWAP_CONDITIONS  # order test: helper after the reasoning, not in the user turn
    base = fmt.render(s["system"], with_helper(s["messages"], None if last else helper), replay["tools"],
                      thinking=True)
    prefix = fmt.prefix(base, think, after=helper if last else None)
    n = len(tok(prefix, add_special_tokens=False)["input_ids"])
    print(f"\n== {s['id']} under {args.condition} (reasoning = Qwen3-14B's, for the format check): "
          f"{n} tokens; ground truth {s['gt_tool']}")
    print("-" * 80)
    print(prefix[-args.tail:])
    print("-" * 80)
    print("\n== how two candidates continue the prompt (tokens after the shared part)")
    for name in tool_names(replay)[:2]:
        full = tok(prefix + name + fmt.name_close, add_special_tokens=False)["input_ids"]
        pre = tok(prefix, add_special_tokens=False)["input_ids"]
        i = 0
        while i < min(len(pre), len(full)) and pre[i] == full[i]:
            i += 1
        print(f"  {name}: {[tok.decode([t]) for t in full[i:]]}")


if __name__ == "__main__":
    main()
