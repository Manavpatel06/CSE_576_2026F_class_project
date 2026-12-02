"""Worked example of one decision point across models, built from saved results (no GPU).

For a decision point, shows the conversation so far, the helper block that gets
injected, and for each model: its tool-call format, the end of its own reasoning,
its most likely wrong tool B, the rewritten last sentence, and P(tool) under every
condition. Meant for walking someone through what the pipeline does.

  python make_example.py                      # picks the 2 most informative points
  python make_example.py --snapshot t7_a1     # a specific point

Writes results/models/example_<id>.md
"""

import argparse
import json
import re
from pathlib import Path

from common import (
    CONDITIONS, REPLAY_PATH, RESULTS_DIR, action_phrase, load_replay, make_helper, redirect_reasoning,
)
from compare_models import find_runs

DEFAULT_OPEN = '<tool_call>\n{"name": "'  # Qwen3-14B run predates run_info.json

COND_TEXT = {
    "ctx": "conversation only, empty reasoning",
    "ctx+R": "+ model's own reasoning R",
    "ctx+H": "+ helper H (suggests A), no reasoning",
    "ctx+H+R": "+ helper H + own reasoning R",
    "ctx+Hwrong+R": "+ wrong helper (suggests B) + own reasoning R",
    "ctx+H+RtoB": "+ helper H + R with last sentence pointing to B",
    "ctx+Hwrong": "+ wrong helper alone (control)",
    "ctx+RtoB": "+ R with last sentence pointing to B (control)",
    "ctx+Fill+R": "+ neutral filler (same length as H) + R",
}


def sentences(text: str) -> list:
    return [s for s in re.split(r"(?<=[.!?])\s+", " ".join(text.split())) if s]


def short(text: str, n: int = 220) -> str:
    t = " ".join(str(text).split())
    return t if len(t) <= n else t[: n - 1] + "…"


def load_run(d: Path, snaps_path: Path):
    dists = {json.loads(x)["snapshot"]: json.loads(x) for x in open(d / "rq4_dists.jsonl") if x.strip()}
    snaps = {json.loads(x)["id"]: json.loads(x) for x in open(snaps_path) if x.strip()} \
        if snaps_path.exists() else {}
    info = json.loads((d / "run_info.json").read_text()) if (d / "run_info.json").exists() else {}
    return dists, snaps, info


def interest(sid, runs):
    """Prefer points where every model's own reasoning is right, the helper alone moves P(A),
    and rewriting the last sentence flips the decision for some model."""
    score = 0.0
    for _, _, dists, snaps, _ in runs:
        d = dists[sid]
        A, B, ds = d["gt_tool"], d["wrong_tool"], d["dists"]
        own_ok = max(ds["ctx+R"], key=ds["ctx+R"].get) == A
        score += 2 * own_ok
        score += abs(ds["ctx+H"][A] - ds["ctx"][A])
        score += max(ds["ctx+RtoB"], key=ds["ctx+RtoB"].get) == B
        score -= 3 * bool(snaps.get(sid, {}).get("truncated"))
    return score


def context_lines(s: dict) -> list:
    out = [f"1. **Customer:** \"{short(s['opening'], 400)}\""]
    i = 2
    for m in s["messages"][1:]:
        if m.get("tool_calls"):
            for c in m["tool_calls"]:
                args = json.dumps(c["function"]["arguments"])
                out.append(f"{i}. **Agent calls** `{c['function']['name']}({short(args, 120)})`")
                i += 1
        elif m["role"] == "tool":
            out.append(f"{i}. **Tool returns:** `{short(m['content'], 160)}`")
            i += 1
        else:
            who = "Agent" if m["role"] == "assistant" else "Customer"
            out.append(f"{i}. **{who}:** \"{short(m['content'], 200)}\"")
            i += 1
    return out


def write_example(sid, runs, replay, out_dir: Path) -> Path:
    base = next(snaps[sid] for _, _, _, snaps, _ in runs if sid in snaps)
    A = base["gt_tool"]
    H = make_helper(base["messages"], A, replay)
    L = [
        f"# Worked example: decision point `{sid}`",
        "",
        f"Airline task {base['task_id']}, ground-truth step {base['k']}. "
        f"The correct next tool is **A = `{A}`**. Every model sees exactly this conversation; "
        "only the reasoning is each model's own.",
        "",
        "## The conversation so far",
        "",
        *context_lines(base),
        "",
        "## The helper block H (IRMA-style, suggests A)",
        "",
        "Appended to the latest customer message. The wrong helper is the same block built for B.",
        "",
        "```",
        H,
        "```",
        "",
    ]
    summary = []
    for model, label, dists, snaps, info in runs:
        d, s = dists[sid], snaps.get(sid, {})
        B, ds = d["wrong_tool"], d["dists"]
        R = s.get("reasoning", "")
        sents = sentences(R)
        fmt = info.get("chat_format", {})
        call_open = fmt.get("call_open", DEFAULT_OPEN).replace("\n", "\\n")
        name_close = fmt.get("name_close", '"')
        L += [f"## {label}", ""]
        L += [f"- Tool-call format the score is read at: `{call_open}` + tool name + `{name_close}`",
              f"- Own reasoning: {len(sents)} sentence{'s' if len(sents) != 1 else ''}"
              + (", hit the token cap" if s.get("truncated") else "")
              + f". Its favourite wrong tool: **B = `{B}`**.", ""]
        if sents:
            L += ["Last three sentences of its reasoning (tool names masked as [TOOL]):", ""]
            L += [f"> {x}" for x in sents[-3:]]
            rewritten = sentences(redirect_reasoning(R, action_phrase(replay, B)))[-1]
            L += ["", f"Rewritten last sentence for the B conditions: *{rewritten}*", ""]
        L += ["| Condition | What the model sees | P(A) | P(B) | Top tool |", "|---|---|---|---|---|"]
        for c, *_ in CONDITIONS:
            p = ds[c]
            top = max(p, key=p.get)
            mark = "A" if top == A else ("B" if top == B else top)
            L.append(f"| `{c}` | {COND_TEXT[c]} | {p[A]:.2f} | {p[B]:.2f} | {mark} |")
        L.append("")
        own = max(ds["ctx+R"], key=ds["ctx+R"].get)
        summary.append(
            f"- **{label}:** P(A) {ds['ctx'][A]:.2f} with the conversation only, {ds['ctx+H'][A]:.2f} with the "
            f"helper, {ds['ctx+R'][A]:.2f} with its own reasoning (top pick: "
            f"{'A' if own == A else '`' + own + '`'}), {ds['ctx+H+R'][A]:.2f} with both. "
            f"A wrong helper gives P(A) {ds['ctx+Hwrong'][A]:.2f} on its own but {ds['ctx+Hwrong+R'][A]:.2f} "
            f"once the model's reasoning is there. "
            f"Rewriting only the last sentence of the reasoning toward B gives P(A) {ds['ctx+RtoB'][A]:.2f}, "
            f"and {ds['ctx+H+RtoB'][A]:.2f} even with the correct helper present.")
    L += ["## What this point shows", "", *summary, ""]
    path = out_dir / f"example_{sid}.md"
    path.write_text("\n".join(L))
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=str(RESULTS_DIR))
    ap.add_argument("--replay", default=str(REPLAY_PATH))
    ap.add_argument("--snapshot", action="append", help="decision point id, e.g. t7_a1 (repeatable)")
    ap.add_argument("--n", type=int, default=2, help="how many points to pick when --snapshot is not given")
    ap.add_argument("--out", default=None, help="default: <results-root>/models")
    args = ap.parse_args()
    root = Path(args.results_root)
    out = Path(args.out or root / "models")
    out.mkdir(parents=True, exist_ok=True)
    replay = load_replay(args.replay)

    runs = [(m, label, *load_run(d, sp)) for m, label, d, sp in find_runs(root)]
    common = set.intersection(*(set(r[2]) for r in runs))
    common = {sid for sid in common if all(sid in r[3] for r in runs)}
    ids = args.snapshot or sorted(common, key=lambda sid: -interest(sid, runs))[: args.n]
    for sid in ids:
        print("wrote", write_example(sid, runs, replay, out))


if __name__ == "__main__":
    main()
