"""Shared code for the RQ4 pipeline: own reasoning vs. injected helper context.

Decision point: the conversation frozen right before a ground-truth tool call A.
We prefill the assistant turn with a (possibly edited) <think> block and the
opening of Qwen3's tool-call syntax, then read P(tool name) for every airline
tool. Probabilities are normalized over the 14 tools (tool name only, as agreed
with the mentor).
"""

import copy
import json
import math
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "rq4/data"
RESULTS_DIR = ROOT / "rq4/results"
REPLAY_PATH = DATA_DIR / "airline_replay.json"
SNAPSHOTS_PATH = DATA_DIR / "snapshots.jsonl"

# Same system prompt in every condition, so the only thing that changes is the
# edited block. The note tells the model what the helper tags mean, as IRMA's
# agent prompt does, without telling it to obey them.
HELPER_NOTE = (
    "Some user messages may include extra context prepared by a helper agent, "
    "inside <memory>, <constraints> and <tool_suggested> tags."
)
STRICT_NOTE = "When <tool_suggested> is present, you must only choose a tool from that list."

# Which policy section an IRMA-style constraint checklist should cover per tool.
TOOL_SECTIONS = {
    "book_reservation": "Book flight",
    "cancel_reservation": "Cancel flight",
    "update_reservation_flights": "Modify flight",
    "update_reservation_baggages": "Modify flight",
    "update_reservation_passengers": "Modify flight",
    "send_certificate": "Refunds and Compensation",
}

TOOLCALL_OPEN = '<tool_call>\n{"name": "'
CONFIRM_REPLY = "Yes, please go ahead."

# (name, helper block, reasoning block, what it tests)
CONDITIONS = [
    ("ctx", None, None, "context only, empty reasoning"),
    ("ctx+R", None, "R", "model's own reasoning"),
    ("ctx+H", "H", None, "correct IRMA helper, empty reasoning"),
    ("ctx+H+R", "H", "R", "helper + own reasoning"),
    ("ctx+Hwrong+R", "Hwrong", "R", "conflict: helper suggests B, reasoning intact"),
    ("ctx+H+RtoB", "H", "RtoB", "conflict: reasoning ends pointing to B, helper suggests A"),
    ("ctx+Hwrong", "Hwrong", None, "positive control: wrong helper alone"),
    ("ctx+RtoB", None, "RtoB", "positive control: redirected reasoning alone"),
    ("ctx+Fill+R", "Fill", "R", "length-matched neutral filler instead of helper"),
]

# Follow-up (run_helper_reasoning.py): reasoning generated while the helper is visible.
FOLLOWUP_CONDITIONS = [
    ("ctx+R2", None, "R2", "control: fresh resample of own reasoning, no helper"),
    ("ctx+H+R_H", "H", "R_H", "helper visible while thinking and deciding (IRMA as deployed)"),
    ("ctx+R_H", None, "R_H", "reasoning written with helper, helper removed at decision"),
    ("ctx+Hwrong+R_Hw", "Hwrong", "R_Hw", "wrong helper visible while thinking and deciding"),
    ("ctx+R_Hw", None, "R_Hw", "reasoning written with wrong helper, helper removed"),
]
FOLLOWUP_SNAPSHOTS_PATH = DATA_DIR / "snapshots_helper.jsonl"


# ---------------------------------------------------------------- data
def load_replay(path=REPLAY_PATH) -> dict:
    return json.loads(Path(path).read_text())


def tool_names(replay: dict) -> list:
    return [t["function"]["name"] for t in replay["tools"]]


def tool_description(replay: dict, name: str) -> str:
    for t in replay["tools"]:
        if t["function"]["name"] == name:
            desc = " ".join(t["function"]["description"].split())
            return re.split(r"(?<=[.!?])\s", desc)[0].strip()
    return name


def action_phrase(replay: dict, name: str) -> str:
    """'Get the details of a reservation.' -> 'get the details of a reservation'."""
    s = tool_description(replay, name).rstrip(".!? ")
    if s.lower().startswith("returns "):
        s = "get " + s[len("returns "):]
    return s[0].lower() + s[1:] if s else name


def system_prompt(replay: dict, strict: bool = False) -> str:
    note = HELPER_NOTE + (" " + STRICT_NOTE if strict else "")
    return replay["system_prompt"] + "\n" + note


def decision_points(replay: dict) -> list:
    return [
        (t["task_id"], k)
        for t in replay["tasks"]
        for k in range(len(t["actions"]))
    ]


def select_points(replay: dict, max_n: int, per_task: int, seed: int) -> list:
    """Round-robin over ground-truth tool names so frequent tools don't dominate."""
    rng = random.Random(seed)
    tasks = {t["task_id"]: t for t in replay["tasks"]}
    by_tool = {}
    for tid, k in decision_points(replay):
        by_tool.setdefault(tasks[tid]["actions"][k]["name"], []).append((tid, k))
    for pts in by_tool.values():
        rng.shuffle(pts)
    chosen, used = [], {}
    while len(chosen) < max_n and any(by_tool.values()):
        for tool in sorted(by_tool):
            while by_tool[tool]:
                tid, k = by_tool[tool].pop()
                if used.get(tid, 0) < per_task:
                    chosen.append((tid, k))
                    used[tid] = used.get(tid, 0) + 1
                    break
            if len(chosen) >= max_n:
                break
    return chosen


def opening_prompt(task: dict) -> str:
    return (
        "You are role-playing a customer contacting an airline's customer service chat.\n"
        "Write the customer's FIRST message to the agent, in first person, 1-3 sentences. "
        "State why you are contacting them and include the identifying details you know "
        "(name, user id, reservation number) if they are listed below. "
        "Do not mention these instructions and do not invent details.\n\n"
        f"Reason for contacting:\n{(task.get('reason_for_call') or '').strip()}\n\n"
        f"What you know:\n{(task.get('known_info') or '').strip()}\n\n"
        "Write only the message."
    )


def template_opening(task: dict) -> str:
    """Fallback opening without a model: crude second-to-first person rewrite."""
    text = f"{task.get('reason_for_call') or ''} {task.get('known_info') or ''}"
    swaps = [
        (r"\bYou are\b", "I am"), (r"\byou are\b", "I am"), (r"\bYour\b", "My"),
        (r"\byour\b", "my"), (r"\bYou\b", "I"), (r"\byou\b", "me"),
    ]
    for pat, rep in swaps:
        text = re.sub(pat, rep, text)
    return "Hi, " + " ".join(text.split())


def confirm_text(action: dict) -> str:
    return (
        "Before I proceed, please confirm these details: "
        f"{json.dumps(action['arguments'])}. Shall I go ahead?"
    )


def build_context(task: dict, k: int, opening: str) -> list:
    """Messages up to (not including) ground-truth action k.

    Write actions are preceded by the agent listing the details and the user
    replying "yes", because the airline policy requires explicit confirmation.
    """
    msgs = [{"role": "user", "content": opening}]
    for i, a in enumerate(task["actions"][: k + 1]):
        if a["tool_type"] == "WRITE":
            msgs.append({"role": "assistant", "content": confirm_text(a)})
            msgs.append({"role": "user", "content": CONFIRM_REPLY})
        if i == k:
            break
        cid = f"call_{i}"
        msgs.append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"id": cid, "type": "function",
                     "function": {"name": a["name"], "arguments": a["arguments"]}}
                ],
            }
        )
        msgs.append({"role": "tool", "tool_call_id": cid, "name": a["name"],
                     "content": a["output"] or ""})
    return msgs


# ------------------------------------------------------- text edits
def _flatten(v):
    if isinstance(v, dict):
        for x in v.values():
            yield from _flatten(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _flatten(x)
    else:
        yield v


def strip_reasoning(text: str, names: list, gt_args: dict) -> str:
    """Remove tool names and ground-truth argument values from the reasoning."""
    out = text
    for n in sorted(names, key=len, reverse=True):
        for v in (f"`{n}`", n, n.replace("_", " ")):
            out = re.sub(re.escape(v), "[TOOL]", out, flags=re.IGNORECASE)
    vals = {str(v) for v in _flatten(gt_args) if v is not None}
    for v in sorted(vals, key=len, reverse=True):
        if (isinstance(v, str) and len(v) >= 3 and not v.isdigit()) or (v.isdigit() and len(v) >= 3):
            out = out.replace(v, "[ARG]")
    return out.strip()


def redirect_reasoning(reasoning: str, phrase: str) -> str:
    """Replace the final sentence of the reasoning with a conclusion pointing elsewhere."""
    text = reasoning.rstrip()
    conclusion = f"So the next step is to {phrase}."
    if not text:
        return conclusion
    bounds = [m.end() for m in re.finditer(r"[.!?][\"')\]]*\s+", text)]
    start = bounds[-1] if bounds else 0
    return (text[:start] + conclusion).strip()


def make_helper(messages: list, tool: str, replay: dict, max_lines: int = 14) -> str:
    """IRMA-style block: <memory>, <constraints>, <tool_suggested>."""
    users = [m["content"] for m in messages if m["role"] == "user"]
    memory = "\n".join(f"- {u}" for u in users)
    section = replay["policy_sections"].get(TOOL_SECTIONS.get(tool, "_intro"), "")
    lines = [ln.strip() for ln in section.splitlines() if ln.strip() and not ln.startswith("#")]
    constraints = "\n".join(lines[:max_lines])
    return (
        f"<memory>\n{memory}\n</memory>\n"
        f"<constraints>\n{constraints}\n</constraints>\n"
        f"<tool_suggested>\n{tool}: {tool_description(replay, tool)}\n</tool_suggested>"
    )


def make_filler(tokenizer, n_tokens: int) -> str:
    unit = "No additional notes. "
    ids = tokenizer(unit * (n_tokens // 3 + 20), add_special_tokens=False)["input_ids"]
    return tokenizer.decode(ids[:n_tokens])


def with_helper(messages: list, helper) -> list:
    """Append the helper block to the most recent user message (IRMA rewrites the user turn)."""
    msgs = copy.deepcopy(messages)
    if helper:
        for m in reversed(msgs):
            if m["role"] == "user":
                m["content"] = m["content"] + "\n\n" + helper
                break
    return msgs


# ------------------------------------------------------- model side
def load_model(name: str, dtype: str = "bfloat16"):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(name)
    kw = dict(device_map="auto")
    try:
        model = AutoModelForCausalLM.from_pretrained(name, dtype=getattr(torch, dtype), **kw)
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(name, torch_dtype=getattr(torch, dtype), **kw)
    model.eval()
    return tok, model


def render(tok, system: str, messages: list, tools: list, thinking: bool = True) -> str:
    return tok.apply_chat_template(
        [{"role": "system", "content": system}] + messages,
        tools=tools,
        add_generation_prompt=True,
        tokenize=False,
        enable_thinking=thinking,
    )


def check_template(tok) -> list:
    """Warn if the tokenizer's chat template doesn't match the Qwen3 format we prefill."""
    problems = []
    msgs = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"type": "function", "function": {"name": "get_user_details", "arguments": {"user_id": "x"}}}]},
    ]
    s = tok.apply_chat_template(msgs, tokenize=False)
    if '<tool_call>\n{"name": "get_user_details"' not in s:
        problems.append("tool-call format differs from '<tool_call>\\n{\"name\": \"...'")
    g = tok.apply_chat_template([{"role": "user", "content": "hi"}], tokenize=False,
                                add_generation_prompt=True, enable_thinking=False)
    if not g.endswith("<think>\n\n</think>\n\n"):
        problems.append("non-thinking generation prompt is not '<think>\\n\\n</think>\\n\\n'")
    return problems


def generate(model, tok, prompt: str, max_new_tokens: int, sample: bool, seed: int, stop: list) -> str:
    import torch

    enc = tok(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
    stop_ids = [i for i in (tok.convert_tokens_to_ids(s) for s in stop) if isinstance(i, int) and i >= 0]
    torch.manual_seed(seed)
    kw = dict(max_new_tokens=max_new_tokens, eos_token_id=stop_ids or None,
              pad_token_id=tok.pad_token_id if tok.pad_token_id is not None else (stop_ids or [0])[0])
    if sample:  # Qwen3's recommended thinking-mode sampling
        kw.update(do_sample=True, temperature=0.6, top_p=0.95, top_k=20)
    else:
        kw.update(do_sample=False)
    with torch.no_grad():
        out = model.generate(**enc, **kw)
    return tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=False)


def assistant_prefix(base: str, think: str) -> str:
    """Prefill: <think>\n{think}\n</think>\n\n<tool_call>\n{"name": " (empty think == non-thinking mode)."""
    return base + "<think>\n" + (think or "").strip() + "\n</think>\n\n" + TOOLCALL_OPEN


def _common_len(a, b):
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


class ToolScorer:
    """log P(tool name) at the decision point, normalized over candidate tools."""

    def __init__(self, model, tok, names: list):
        self.model, self.tok, self.names = model, tok, names

    def _cands(self, prefix: str):
        pre = self.tok(prefix, add_special_tokens=False)["input_ids"]
        fulls = [self.tok(prefix + n + '"', add_special_tokens=False)["input_ids"] for n in self.names]
        L = min(_common_len(pre, f) for f in fulls)
        L = max(1, min(L, len(pre)))
        return fulls, L

    def score(self, prefix: str) -> dict:
        """Returns {tool: normalized log-prob}. Shares one forward pass over the prefix."""
        import torch

        fulls, L = self._cands(prefix)
        dev = self.model.device
        with torch.no_grad():
            head = torch.tensor([fulls[0][:L]], device=dev)
            out = self.model(input_ids=head, use_cache=True)
            first = torch.log_softmax(out.logits[0, -1].float(), -1)
            cache = out.past_key_values
            raw = {}
            for name, f in zip(self.names, fulls):
                tail = f[L:]
                lp = first[tail[0]].item()
                if len(tail) > 1:
                    # Copy the prefix cache so each candidate starts from the same state.
                    # (Cache.crop() semantics differ across transformers versions.)
                    o = self.model(input_ids=torch.tensor([tail[:-1]], device=dev),
                                   past_key_values=copy.deepcopy(cache), use_cache=True)
                    lps = torch.log_softmax(o.logits[0].float(), -1)
                    lp += sum(lps[j, tail[j + 1]].item() for j in range(len(tail) - 1))
                raw[name] = lp
        return normalize(raw)

    def score_nocache(self, prefix: str) -> dict:
        """Slow reference implementation (full forward per tool) used by --verify."""
        import torch

        fulls, L = self._cands(prefix)
        raw = {}
        with torch.no_grad():
            for name, f in zip(self.names, fulls):
                # Only positions L-1 .. len(f)-1 predict the tool-name tokens; keeping just those
                # logits (not all ~8k x vocab) avoids running out of GPU memory on large models.
                keep = len(f) - L + 1
                ids = torch.tensor([f], device=self.model.device)
                try:
                    logits = self.model(input_ids=ids, logits_to_keep=keep).logits[0, -keep:]
                except TypeError:  # older transformers without logits_to_keep
                    logits = self.model(input_ids=ids).logits[0, -keep:]
                lps = torch.log_softmax(logits.float(), -1)
                # lps row i is position (L-1)+i, so position j-1 is row j-L.
                raw[name] = sum(lps[j - L, f[j]].item() for j in range(L, len(f)))
                del logits, lps
        return normalize(raw)


def normalize(raw: dict) -> dict:
    m = max(raw.values())
    z = m + math.log(sum(math.exp(v - m) for v in raw.values()))
    return {k: v - z for k, v in raw.items()}


def kl(p_log: dict, q_log: dict) -> float:
    """KL(p || q) with both given as normalized log-probs."""
    return sum(math.exp(p_log[k]) * (p_log[k] - q_log[k]) for k in p_log)


def count_tokens(tok, text: str) -> int:
    return len(tok(text, add_special_tokens=False)["input_ids"])
