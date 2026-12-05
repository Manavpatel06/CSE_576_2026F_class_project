"""Shared code for the RQ4 pipeline: own reasoning vs. injected helper context.

Decision point: the conversation frozen right before a ground-truth tool call A.
We prefill the assistant turn with a (possibly edited) <think> block and the
opening of the model's own tool-call syntax, then read P(tool name) for every
airline tool. Probabilities are normalized over the 14 tools (tool name only, as
agreed with the mentor).

Model-agnostic since the multi-model run: ChatFormat reads each model's chat
template to find how it writes tool calls (Qwen3: <tool_call>{"name": "...",
Qwen3.6: <tool_call><function=...>), whether it keeps a system message, and
whether its generation prompt already opens <think>. Models whose template has no
tool support (Phi-4-reasoning) get the tool list and Qwen3's JSON tool-call format
in plain text.
"""

import copy
import json
import math
import os
import random
import re
from pathlib import Path

# transformers >= 5.2x downloads optimized GPU kernels from the Hugging Face Hub at load time
# (kernels-community/activation, kernels-community/fla). GPU jobs run offline, and the RQ3
# pilot used the plain PyTorch implementations, so keep those: same numerics as the team.
os.environ.setdefault("USE_HUB_KERNELS", "NO")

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

# Order test (run_swap.py, asked for in the Dec 4 meeting). In CONDITIONS the helper sits in
# the user turn, so it always comes BEFORE the reasoning. Here it is moved to right AFTER the
# reasoning, just before the tool call; everything else (A, B, R, the blocks) is unchanged.
# Each row names the CONDITIONS row it mirrors, so the two orders compare point by point.
SWAP_CONDITIONS = [
    ("ctx+R+H", "H", "R", "helper after own reasoning", "ctx+H+R"),
    ("ctx+R+Hwrong", "Hwrong", "R", "conflict, helper last: wrong helper after own reasoning", "ctx+Hwrong+R"),
    ("ctx+RtoB+H", "H", "RtoB", "conflict, helper last: helper after reasoning redirected to B", "ctx+H+RtoB"),
    ("ctx+R+Fill", "Fill", "R", "length-matched filler after own reasoning (control)", "ctx+Fill+R"),
]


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


# ------------------------------------------------------- models
# Sampling for the model's own reasoning. The Qwen models use the settings the team
# agreed on (Qwen's thinking-mode recommendation). Phi-4-reasoning uses its model
# card's settings and a longer budget: with greedy decoding or Qwen's settings it
# tends to loop until the token cap (seen in the RQ3 pilot).
QWEN_SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20}
BASE_MODEL = "Qwen/Qwen3-14B"
MODEL_PRESETS = {
    "Qwen/Qwen3-14B": {"tag": "qwen3_14b", "label": "Qwen3-14B",
                       "sampling": QWEN_SAMPLING, "max_think_tokens": 1536},
    # Revisions pinned to the ones Punarva's RQ3 multi-model pilot used, so RQ3 and RQ4
    # run on the same checkpoints.
    "Qwen/Qwen3.6-27B": {"tag": "qwen3.6_27b", "label": "Qwen3.6-27B",
                         "revision": "8f33b98937c6031bb49e713dee3e8e185aafd26f",
                         "sampling": QWEN_SAMPLING, "max_think_tokens": 1536},
    "microsoft/Phi-4-reasoning": {"tag": "phi4_reasoning", "label": "Phi-4-reasoning (14B)",
                                  "revision": "1de18ec97600877ce63dbf60c73b998da99f0195",
                                  "sampling": {"temperature": 0.8, "top_p": 0.95, "top_k": 50},
                                  "max_think_tokens": 4096},
    # Team-wide common model (Dec 4 meeting). Harmony chat format; OpenAI's recommended
    # sampling (temperature 1, top-p 1, no top-k) and the template's default reasoning effort
    # (medium). No revision pinned yet: run_info.json records the commit that was used.
    # The MXFP4 weights are dequantized to bf16 at load time (A100 has no MXFP4 kernels).
    "openai/gpt-oss-20b": {"tag": "gpt_oss_20b", "label": "GPT-OSS-20B",
                           "sampling": {"temperature": 1.0, "top_p": 1.0, "top_k": 0},
                           "max_think_tokens": 2048, "mxfp4_dequantize": True,
                           "download_ignore": ["original/*", "metal/*"]},
}


def preset(model: str) -> dict:
    """Settings for a model; unknown models get the Qwen settings and a tag from their name."""
    if model in MODEL_PRESETS:
        return copy.deepcopy(MODEL_PRESETS[model])
    short = model.rstrip("/").split("/")[-1]
    tag = re.sub(r"[^a-z0-9.]+", "_", short.lower()).strip("_")
    return {"tag": tag, "label": short, "sampling": dict(QWEN_SAMPLING), "max_think_tokens": 1536}


def model_paths(model: str):
    """(snapshots file with this model's own reasoning, results folder).

    Qwen3-14B keeps the original locations; every other model gets its own files, and
    all of them share the same decision-point contexts from data/snapshots.jsonl.
    """
    if model == BASE_MODEL:
        return SNAPSHOTS_PATH, RESULTS_DIR
    tag = preset(model)["tag"]
    return DATA_DIR / f"snapshots_{tag}.jsonl", RESULTS_DIR / tag


def load_model(name: str, dtype: str = "bfloat16"):
    """Load a text model in `dtype`. Qwen3.6 ships as an image-text-to-text model, so the
    causal-LM loader is tried first and the multimodal loaders after it."""
    import torch
    import transformers
    from transformers import AutoTokenizer

    rev = preset(name).get("revision")
    tok = AutoTokenizer.from_pretrained(name, revision=rev)
    dt = getattr(torch, dtype)
    extra = {}
    if preset(name).get("mxfp4_dequantize"):
        try:  # GPT-OSS: MXFP4 kernels need Hopper + Hub kernels; dequantize to bf16 instead
            from transformers import Mxfp4Config
            extra["quantization_config"] = Mxfp4Config(dequantize=True)
        except ImportError:
            print("NOTE: transformers has no Mxfp4Config; loading GPT-OSS with its default quantization")
    errors = []
    for qkw in ([extra, {}] if extra else [{}]):  # if the dequantize option is refused, load as shipped
        for cls_name in ("AutoModelForCausalLM", "AutoModelForImageTextToText", "AutoModelForMultimodalLM"):
            cls = getattr(transformers, cls_name, None)
            if cls is None:
                continue
            for dkw in ({"dtype": dt}, {"torch_dtype": dt}):
                try:
                    model = cls.from_pretrained(name, revision=rev, device_map="auto", **dkw, **qkw)
                except TypeError as e:  # older transformers only knows torch_dtype
                    errors.append(f"{cls_name}{' +dequantize' if qkw else ''}: {e}")
                    continue
                except (ValueError, KeyError) as e:  # this auto class doesn't cover the model
                    errors.append(f"{cls_name}{' +dequantize' if qkw else ''}: {e}")
                    break
                model.eval()
                print(f"loaded {name}@{rev or 'default'} with {cls_name} ({dtype}"
                      f"{', MXFP4 dequantized' if qkw else ''}), commit {resolved_revision(model)}, "
                      f"transformers {transformers.__version__}, torch {torch.__version__}")
                return tok, model
    raise RuntimeError(f"could not load {name}:\n" + "\n".join(errors))


def resolved_revision(model):
    """Hub commit the weights came from (recorded in run_info.json when no revision is pinned)."""
    return getattr(getattr(model, "config", None), "_commit_hash", None)


# ------------------------------------------------------- chat formats
PROBE_TOOL = "zzprobe_lookup"
PROBE_DESC = "ZZPROBE tool description."
PROBE_SYS = "ZZPROBE system text."
HERMES_OPEN = TOOLCALL_OPEN  # Qwen3 / Hermes JSON tool-call opening


def hermes_tools_text(tools: list) -> str:
    """Tool list + call format in plain text, for templates that can't render tools (Qwen3's wording)."""
    lines = "\n".join(json.dumps(t) for t in tools)
    return (
        "# Tools\n\nYou may call one or more functions to assist with the user query.\n\n"
        "You are provided with function signatures within <tools></tools> XML tags:\n"
        f"<tools>\n{lines}\n</tools>\n\n"
        "For each function call, return a json object with function name and arguments "
        "within <tool_call></tool_call> XML tags:\n<tool_call>\n"
        '{"name": <function-name>, "arguments": <args-json-object>}\n</tool_call>'
    )


HARMONY_THINK_OPEN = "<|channel|>analysis<|message|>"
HARMONY_THINK_CLOSE = "<|end|><|start|>assistant"
HARMONY_STOPS = ["<|end|>", "<|call|>", "<|return|>"]


class ChatFormat:
    """How one model's chat template writes system text, tool calls and thinking.

    Found by rendering small probe conversations with the model's own tokenizer:
      native_tools  template renders the tool list and assistant tool calls itself
      call_open     text that opens a tool call, up to the tool name
                    ('<tool_call>\\n{"name": "' for Qwen3, '<tool_call>\\n<function=' for Qwen3.6,
                    ' to=functions.' for GPT-OSS's Harmony template)
      name_close    text right after the tool name ('"', '>', or a Harmony token)
      keeps_system  template keeps a system message (Phi-4-reasoning's drops it)
      think_open    what to append to the generation prompt to be inside the reasoning
                    ('' when the prompt already ends with '<think>\\n', as in Qwen3.6;
                    the analysis-channel header for Harmony)
      think_close   text between the reasoning and the tool call ('\\n</think>\\n\\n', or
                    '<|end|><|start|>assistant': Harmony puts the call in a new message)
      think_stops   strings that end the reasoning when the model writes it
      harmony       GPT-OSS's Harmony format
    For Harmony the template writes earlier calls as '<|start|>assistant to=functions.NAME', but the
    model may write '<|channel|>commentary to=functions.NAME <|constrain|>' itself; probe_call_form()
    checks on the GPU and switches to the model's own form (call_source = 'model').
    """

    def __init__(self, tok):
        self.tok = tok
        gen = self._apply([{"role": "user", "content": "hi"}], gen=True, thinking=True)
        self.harmony = gen.rstrip().endswith("<|start|>assistant")
        self.native_tools, self.call_open, self.name_close = self._probe_tools()
        self.call_source = "template"
        sys_probe = [{"role": "system", "content": PROBE_SYS}, {"role": "user", "content": "hi"}]
        self.keeps_system = PROBE_SYS in self._apply(sys_probe)
        if self.harmony:
            self.think_open, self.think_close = HARMONY_THINK_OPEN, HARMONY_THINK_CLOSE
            self.think_stops = list(HARMONY_STOPS)
            return
        if gen.endswith("<think>\n"):
            self.think_open = ""
        elif gen.endswith("<think>"):
            self.think_open = "\n"
        else:
            self.think_open = "<think>\n"
        self.think_close, self.think_stops = "\n</think>\n\n", ["</think>"]

    def _apply(self, msgs, tools=None, gen=False, thinking=True):
        kw = {"tokenize": False, "add_generation_prompt": gen, "enable_thinking": thinking}
        if tools:
            kw["tools"] = tools
        return self.tok.apply_chat_template(msgs, **kw)

    def _probe_tools(self):
        schema = [{"type": "function", "function": {
            "name": PROBE_TOOL, "description": PROBE_DESC,
            "parameters": {"type": "object", "properties": {"x": {"type": "string", "description": "x"}},
                           "required": ["x"]}}}]
        msgs = [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": "c0", "type": "function", "function": {"name": PROBE_TOOL, "arguments": {"x": "y"}}}]},
            {"role": "tool", "tool_call_id": "c0", "name": PROBE_TOOL, "content": "ok"},
            {"role": "user", "content": "thanks"},
        ]
        fallback = (False, HERMES_OPEN, '"')
        try:
            s = self._apply(msgs, tools=schema)
        except Exception as e:  # template refuses tools / tool roles
            print(f"chat template: tool probe failed ({type(e).__name__}: {e}); using plain-text tools")
            return fallback
        if PROBE_DESC not in s:
            return fallback
        m = re.search(r"to=functions\." + re.escape(PROBE_TOOL), s)
        if self.harmony and m:  # '<|start|>assistant to=functions.NAME<|channel|>commentary json<|message|>'
            j = s.rfind("<|start|>assistant", 0, m.start())
            name_at = m.end() - len(PROBE_TOOL)
            head = s[j + len("<|start|>assistant"):name_at] if j >= 0 else " to=functions."
            tail = re.match(r"\s*<\|[a-z_]+\|>", s[m.end():])
            return True, head, tail.group(0) if tail else s[m.end()]
        for m in reversed(list(re.finditer(re.escape(PROBE_TOOL), s))):
            j = s.rfind("<tool_call>", 0, m.start())
            if j >= 0 and m.start() - j <= 40 and m.end() < len(s):
                return True, s[j:m.start()], s[m.end()]
        return fallback

    @staticmethod
    def _plain(m: dict) -> dict:
        """Message without tool roles: calls as JSON <tool_call> text, results as a user turn."""
        if m.get("tool_calls"):
            calls = "\n".join(
                "<tool_call>\n" + json.dumps({"name": c["function"]["name"],
                                              "arguments": c["function"]["arguments"]}) + "\n</tool_call>"
                for c in m["tool_calls"])
            text = (m.get("content") or "").strip()
            return {"role": "assistant", "content": (text + "\n\n" + calls).strip()}
        if m["role"] == "tool":
            return {"role": "user", "content": "<tool_response>\n" + (m.get("content") or "") + "\n</tool_response>"}
        return {"role": m["role"], "content": m.get("content") or ""}

    def render(self, system: str, messages: list, tools=None, thinking: bool = True) -> str:
        """Prompt up to the start of the assistant turn (generation prompt included)."""
        msgs = copy.deepcopy(messages)
        sys_text = system or ""
        if not self.native_tools:
            msgs = [self._plain(m) for m in msgs]
            if tools:
                sys_text = (sys_text + "\n\n" + hermes_tools_text(tools)).strip()
        if sys_text:
            if self.keeps_system:
                msgs = [{"role": "system", "content": sys_text}] + msgs
            else:
                first = next(m for m in msgs if m["role"] == "user")
                first["content"] = sys_text + "\n\n" + first["content"]
        return self._apply(msgs, tools=tools if self.native_tools else None, gen=True, thinking=thinking)

    def thought(self, base: str, think: str) -> str:
        """Prompt + the (possibly empty) reasoning, up to where the tool call starts."""
        return base + self.think_open + (think or "").strip() + self.think_close

    def prefix(self, base: str, think: str, after: str = None) -> str:
        """Prefill: reasoning, then (order test only) the helper block `after` it, then the
        tool-call opening. Empty think = no reasoning. Without `after` the prefill is the same
        as in every earlier run."""
        s = self.thought(base, think)
        if after:  # visible assistant text between the reasoning and the call
            if self.harmony:
                s += "<|channel|>commentary<|message|>" + after.strip() + "<|end|><|start|>assistant"
            else:
                s += after.strip() + "\n\n"
        return s + self.call_open

    def set_call(self, call_open: str, name_close: str, source: str):
        self.call_open, self.name_close, self.call_source = call_open, name_close, source

    def describe(self) -> dict:
        return {"native_tools": self.native_tools, "call_open": self.call_open,
                "name_close": self.name_close, "keeps_system": self.keeps_system,
                "think_open": self.think_open, "think_close": self.think_close,
                "harmony": self.harmony, "call_source": self.call_source}


_FORMATS = {}


def chat_format(tok) -> ChatFormat:
    key = id(tok)
    if key not in _FORMATS:
        _FORMATS[key] = ChatFormat(tok)
    return _FORMATS[key]


def render(tok, system: str, messages: list, tools: list, thinking: bool = True) -> str:
    return chat_format(tok).render(system, messages, tools, thinking)


def check_template(tok) -> list:
    """Notes on how this model's template differs from Qwen3's (for the log)."""
    f = chat_format(tok)
    notes = []
    if f.harmony:
        notes.append("Harmony format (GPT-OSS): reasoning = analysis message, tool call = new assistant "
                     f"message opened by {f.call_open!r}, name closed by {f.name_close!r} "
                     f"(form from the {f.call_source}; run_rq4.py checks it against what the model writes)")
        if not f.native_tools:
            notes.append("template has no tool support: tools and JSON <tool_call> format given in plain text")
        return notes
    if f.call_open != HERMES_OPEN:
        notes.append(f"tool calls open with {f.call_open!r} and the name ends with {f.name_close!r}")
    if not f.native_tools:
        notes.append("template has no tool support: tools and JSON <tool_call> format given in plain text")
    if not f.keeps_system:
        notes.append("template drops system messages: policy prepended to the first user turn")
    if f.think_open != "<think>\n":
        notes.append(f"generation prompt already opens <think> (appending {f.think_open!r})")
    return notes


def generate(model, tok, prompt: str, max_new_tokens: int, sample: bool, seed: int, stop: list,
             sampling: dict = None) -> str:
    import torch

    enc = tok(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
    eos = {tok.eos_token_id} if tok.eos_token_id is not None else set()
    for s in stop:  # stop strings that are single tokens double as EOS ids
        i = tok.convert_tokens_to_ids(s)
        if isinstance(i, int) and i >= 0 and tok.convert_ids_to_tokens(i) == s:
            eos.add(i)
    eos = sorted(eos)
    kw = {"max_new_tokens": max_new_tokens, "eos_token_id": eos or None,
          "pad_token_id": tok.pad_token_id if tok.pad_token_id is not None else (eos or [0])[0]}
    if sample:
        kw.update(do_sample=True, **(sampling or QWEN_SAMPLING))
    else:
        kw.update(do_sample=False, temperature=None, top_p=None, top_k=None)
    torch.manual_seed(seed)
    with torch.no_grad():
        try:  # stop_strings catches '</think>' even when it isn't a single token
            out = model.generate(**enc, **kw, stop_strings=list(stop), tokenizer=tok)
        except (TypeError, ValueError):
            out = model.generate(**enc, **kw)
    return tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=False)


def clean_think(gen: str, tok, stops=("</think>",)) -> tuple:
    """(reasoning text before the first stop string, truncated?) from a generated continuation.
    stops = ChatFormat.think_stops ('</think>', or Harmony's '<|end|>' ...)."""
    cut = [gen.find(s) for s in stops if s in gen]
    truncated = not cut
    raw = gen[:min(cut)] if cut else gen
    for t in {tok.eos_token, "<|im_end|>", "<|endoftext|>", "<|end|>"} - {None}:
        raw = raw.replace(t, "")
    return raw.strip(), truncated


def probe_call_form(model, tok, fmt, thoughts: list, tries: int = 5) -> dict:
    """Harmony only: read off how the model itself opens a tool call after its reasoning.

    `thoughts` = prompts that end right where the call starts (ChatFormat.thought). The model
    continues greedily; the first continuation that addresses 'to=functions.<name>' sets
    call_open / name_close, so tools are scored in the form the model writes. If none does
    (it answers in text instead), the template's form is kept and the log says so."""
    seen = []
    for t in thoughts[:tries]:
        gen = generate(model, tok, t, 32, sample=False, seed=0, stop=["<|message|>", "<|call|>"])
        seen.append(gen[:160])
        m = re.search(r"^((?:(?!<\|message\|>).)*?to=functions\.)([A-Za-z0-9_]+)(\s*<\|[a-z_]+\|>|\s)",
                      gen, re.S)
        if m:
            fmt.set_call(m.group(1), m.group(3), "model")
            return {"call_source": "model", "call_open": fmt.call_open, "name_close": fmt.name_close,
                    "probe_output": gen[:160], "tries": len(seen)}
    print("WARNING: the model did not open a tool call in the probe; keeping the template's call form")
    return {"call_source": "template", "call_open": fmt.call_open, "name_close": fmt.name_close,
            "probe_outputs": seen}


def assistant_prefix(base: str, think: str, fmt: ChatFormat = None) -> str:
    """Prefill for scoring. Without fmt: the original Qwen3 format."""
    if fmt is not None:
        return fmt.prefix(base, think)
    return base + "<think>\n" + (think or "").strip() + "\n</think>\n\n" + TOOLCALL_OPEN


def _common_len(a, b):
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


class ToolScorer:
    """log P(tool name) at the decision point, normalized over candidate tools.

    A candidate is the prefix + tool name + the character that closes the name in this
    model's format ('"' for JSON calls, '>' for Qwen3.6's <function=...>). Its score is
    the sum of the log-probs of the tokens after the part shared by all candidates.
    mode 'cached' runs the shared prefix once and each candidate's tail from a copy of
    its cache; mode 'full' runs every candidate from scratch (reference, slower).
    """

    def __init__(self, model, tok, names: list, fmt: ChatFormat = None, mode: str = "cached"):
        import inspect

        self.model, self.tok, self.names, self.mode = model, tok, names, mode
        self.close = fmt.name_close if fmt is not None else '"'
        # transformers 5.x renames past_key_values -> cache; use whichever this version takes
        params = inspect.signature(model.forward).parameters
        self.cache_kw = "cache" if "cache" in params else "past_key_values"

    def _cands(self, prefix: str):
        pre = self.tok(prefix, add_special_tokens=False)["input_ids"]
        fulls = [self.tok(prefix + n + self.close, add_special_tokens=False)["input_ids"] for n in self.names]
        L = min(_common_len(pre, f) for f in fulls)
        L = max(1, min(L, len(pre)))
        return fulls, L

    def _forward(self, ids, keep=None, **kw):
        """Forward pass; asks for only the last `keep` logits when the model supports it
        (a 7k-token prompt times a 250k vocabulary is several GB of logits otherwise)."""
        if keep:
            try:
                return self.model(input_ids=ids, logits_to_keep=keep, **kw), True
            except TypeError:
                pass
        return self.model(input_ids=ids, **kw), False

    def score(self, prefix: str) -> dict:
        """Returns {tool: normalized log-prob}."""
        if self.mode == "full":
            return self.score_nocache(prefix)
        import torch

        fulls, L = self._cands(prefix)
        dev = self.model.device
        with torch.no_grad():
            head = torch.tensor([fulls[0][:L]], device=dev)
            out, _ = self._forward(head, keep=1, use_cache=True)
            first = torch.log_softmax(out.logits[0, -1].float(), -1)
            cache = getattr(out, "cache", None)
            if cache is None:
                cache = out.past_key_values
            raw = {}
            for name, f in zip(self.names, fulls):
                tail = f[L:]
                lp = first[tail[0]].item()
                if len(tail) > 1:
                    # Copy the prefix cache so each candidate starts from the same state.
                    # (Cache.crop() semantics differ across versions and cache types.)
                    o = self.model(input_ids=torch.tensor([tail[:-1]], device=dev),
                                   **{self.cache_kw: copy.deepcopy(cache)}, use_cache=True)
                    lps = torch.log_softmax(o.logits[0].float(), -1)
                    lp += sum(lps[j, tail[j + 1]].item() for j in range(len(tail) - 1))
                raw[name] = lp
        return normalize(raw)

    def score_nocache(self, prefix: str) -> dict:
        """Reference implementation: one full forward pass per tool."""
        import torch

        fulls, L = self._cands(prefix)
        raw = {}
        cuda = torch.cuda.is_available()
        with torch.no_grad():
            for name, f in zip(self.names, fulls):
                keep = len(f) - L + 1  # logits at positions L-1 .. end
                ids = torch.tensor([f], device=self.model.device)
                try:
                    o, _ = self._forward(ids, keep=keep)
                except torch.OutOfMemoryError:
                    # GPT-OSS's eager attention (sinks; no SDPA) builds several L x L matrices;
                    # a ~9k-token prompt can fail on fragmentation alone. Free the cache, try once more.
                    o = None
                    torch.cuda.empty_cache()
                    o, _ = self._forward(ids, keep=keep)
                lps = torch.log_softmax(o.logits[0].float(), -1)
                off = len(f) - lps.shape[0]  # position of row 0 (0 when all logits came back)
                raw[name] = sum(lps[j - 1 - off, f[j]].item() for j in range(L, len(f)))
                del o, lps
                if cuda:
                    torch.cuda.empty_cache()  # same numbers; keeps long prompts from fragmenting memory
        return normalize(raw)

    def verify(self, prefix: str, tol: float = 0.02) -> float:
        """Max |cached - full| log-prob over tools on one prefix; picks the mode for 'auto'."""
        mode, self.mode = self.mode, "cached"
        fast = self.score(prefix)
        self.mode = mode
        slow = self.score_nocache(prefix)
        return max(abs(fast[n] - slow[n]) for n in self.names)


def normalize(raw: dict) -> dict:
    m = max(raw.values())
    z = m + math.log(sum(math.exp(v - m) for v in raw.values()))
    return {k: v - z for k, v in raw.items()}


def kl(p_log: dict, q_log: dict) -> float:
    """KL(p || q) with both given as normalized log-probs."""
    return sum(math.exp(p_log[k]) * (p_log[k] - q_log[k]) for k in p_log)


def count_tokens(tok, text: str) -> int:
    return len(tok(text, add_special_tokens=False)["input_ids"])
