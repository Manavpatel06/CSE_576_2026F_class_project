"""RQ2 backward unmasking for non-Qwen model families.

Same experiment as rq2_unmask_full.py (full-sequence scoring), but the prompt format,
trace extraction and tool-call position depend on the model family:
  qwen   - Qwen3 chat template, <think>...</think>, <tool_call>{"name": "...
  gptoss - gpt-oss harmony format: analysis channel = trace,
           tool call = <|start|>assistant<|channel|>commentary to=functions.NAME
  think  - generic <think> models whose template has no tool support (Phi-4-reasoning,
           Nemotron): tools + call format go in the system prompt, call = <tool_call>{"name": "...
Scoring: for each tool, score the tokens of (call prefix + name + terminator) that come after
the longest token prefix shared by all candidates, one uncached forward pass per tool, then
renormalise over the tool set.
"""
import argparse, copy, csv, json, os, random, re, time
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer

p = argparse.ArgumentParser()
p.add_argument("--model", required=True)
p.add_argument("--family", choices=["qwen", "gptoss", "think"], required=True)
p.add_argument("--stage", choices=["trace", "unmask", "all"], default="all")
p.add_argument("--points", default="tau_decision_points.jsonl")
p.add_argument("--tools", default="tau_tools.json")
p.add_argument("--policy", default="tau_policy.md")
p.add_argument("--out", default="out")
p.add_argument("--max_new", type=int, default=1536)
p.add_argument("--limit", type=int, default=0)
p.add_argument("--seeds", type=int, default=1)
p.add_argument("--max_margin", type=float, default=0.0)
p.add_argument("--max_steps", type=int, default=0)
p.add_argument("--effort", default="medium", help="gpt-oss reasoning effort")
p.add_argument("--think_sys", default="", help="extra line for 'think' family system prompt, e.g. 'detailed thinking on'")
p.add_argument("--scoring", choices=["cached", "full"], default="cached", help="cached: one prefix pass + KV-cache continuation per tool; full: one uncached pass per tool")
p.add_argument("--check", action="store_true", help="print rendered prompt tail + raw generations, then stop after traces")
args = p.parse_args()
os.makedirs(args.out, exist_ok=True)

dev = "cuda" if torch.cuda.is_available() else "cpu"
t0 = time.time()
tok = AutoTokenizer.from_pretrained(args.model)
model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16, device_map=dev).eval()
print(f"loaded {args.model} ({args.family}) in {time.time()-t0:.0f}s", flush=True)

TOOLS = json.load(open(args.tools))
NAMES = [t["function"]["name"] for t in TOOLS]
assert not any(a != b and b.startswith(a) for a in NAMES for b in NAMES), "a tool name is a prefix of another"
POLICY = open(args.policy).read()
POINTS = [json.loads(l) for l in open(args.points)]
if args.limit:
    POINTS = POINTS[: args.limit]

# ---------------- family-specific prompt / parse / call position ----------------
def _args_json(a):
    return a if isinstance(a, str) else json.dumps(a)

def to_text_messages(messages):
    """For templates without tool support: render past tool calls / results as text,
    using the same <tool_call>/<tool_response> convention the Qwen3 template uses."""
    out = []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            body = (m.get("content") or "").strip()
            for tc in m["tool_calls"]:
                fn = tc.get("function", tc)
                call = json.dumps({"name": fn["name"], "arguments": json.loads(_args_json(fn.get("arguments", {})) or "{}")})
                body += ("\n" if body else "") + "<tool_call>\n" + call + "\n</tool_call>"
            out.append({"role": "assistant", "content": body})
        elif m["role"] == "tool":
            out.append({"role": "user", "content": "<tool_response>\n" + str(m.get("content", "")) + "\n</tool_response>"})
        else:
            out.append({"role": m["role"], "content": m.get("content") or ""})
    # merge consecutive same-role turns (several tool responses in a row)
    merged = []
    for m in out:
        if merged and merged[-1]["role"] == m["role"] == "user":
            merged[-1]["content"] += "\n" + m["content"]
        else:
            merged.append(m)
    return merged

THINK_SYS = (
    "You are a customer service agent. First think step by step inside <think> </think>. "
    "Then respond either with a message to the user, or with exactly one tool call in this format:\n"
    "<tool_call>\n{\"name\": <function-name>, \"arguments\": <args-json-object>}\n</tool_call>\n\n"
    "# Tools\nYou may call the following functions:\n<tools>\n"
    + "\n".join(json.dumps(t) for t in TOOLS) + "\n</tools>\n\n# Policy\n" + POLICY)

def prompt_prefix(messages):
    if args.family == "qwen":
        msgs = [{"role": "system", "content": POLICY}] + messages
        return tok.apply_chat_template(msgs, tools=TOOLS, tokenize=False, add_generation_prompt=True, enable_thinking=True)
    if args.family == "gptoss":
        msgs = [{"role": "system", "content": POLICY}] + [gptoss_msg(m) for m in messages]
        return tok.apply_chat_template(msgs, tools=TOOLS, tokenize=False, add_generation_prompt=True, reasoning_effort=args.effort)
    body = to_text_messages(messages)
    if args.think_sys:  # e.g. Nemotron: the system prompt must be exactly the reasoning switch; instructions go in the first user turn
        body = [dict(m) for m in body]
        body[0]["content"] = THINK_SYS + "\n\n# Conversation\n" + body[0]["content"]
        return tok.apply_chat_template([{"role": "system", "content": args.think_sys}] + body, tokenize=False, add_generation_prompt=True)
    out = tok.apply_chat_template([{"role": "system", "content": THINK_SYS}] + body, tokenize=False, add_generation_prompt=True)
    if "# Tools" not in out:  # template drops system messages (Phi-4-reasoning): put it in the first user turn
        body = [dict(m) for m in body]
        body[0]["content"] = THINK_SYS + "\n\n# Conversation\n" + body[0]["content"]
        out = tok.apply_chat_template(body, tokenize=False, add_generation_prompt=True)
    return out

def gptoss_msg(m):
    if m["role"] == "tool":  # pass JSON tool output as an object so the template does not double-encode it
        try:
            return {"role": "tool", "content": json.loads(m["content"])}
        except Exception:
            return m
    return m

def parse(gen):
    if args.family == "gptoss":
        m = re.search(r"<\|channel\|>analysis<\|message\|>(.*?)<\|end\|>", gen, re.S)
        c = re.search(r"to=functions\.([A-Za-z0-9_]+)", gen)
    else:
        m = re.search(r"<think>(.*?)</think>", gen, re.S)
        c = re.search(r'<tool_call>\s*\{\s*"name"\s*:\s*"([^"]+)"', gen)
    return (m.group(1).strip() if m else None), (c.group(1) if c else None)

def call_text(trace_text):
    if args.family == "gptoss":
        return ("<|channel|>analysis<|message|>" + trace_text + "<|end|>"
                "<|start|>assistant<|channel|>commentary to=functions."), ""
    # qwen and think: generation prompt does not yet contain <think>
    return "<think>\n" + trace_text + "\n</think>\n\n<tool_call>\n{\"name\": \"", '"'

# ---------------- stage 1: generate traces ----------------
def gen_trace(pt):
    text = prompt_prefix(pt["messages"])
    if args.family == "think" and not text.rstrip().endswith("<think>"):
        text += "<think>\n"  # open the reasoning block so every generation has a trace
    ids = tok(text, return_tensors="pt", add_special_tokens=False).to(dev)
    with torch.no_grad():
        out = model.generate(**ids, max_new_tokens=args.max_new, do_sample=False)
    gen = tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=False)
    if args.family != "gptoss" and "<think>" not in gen and "</think>" in gen:
        gen = "<think>" + gen  # template already opened the think block
    trace, pred = parse(gen)
    return dict(id=pt["id"], gold=pt["gold"], pred=pred, ok=(pred == pt["gold"] and bool(trace)), trace=trace, raw=gen)

# ---------------- stage 2: unmasking ----------------
def strip_tool_names(trace):
    out = trace
    for n in sorted(NAMES, key=len, reverse=True):
        for v in {n, n.replace("_", " "), n.replace("_", "-")}:
            out = re.sub(re.escape(v), "[TOOL]", out, flags=re.I)
    return re.sub(r"`\[TOOL\]`", "[TOOL]", out)

def split_sents(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]

FILL = " ..."
def filler(s):
    return (FILL * len(tok(s, add_special_tokens=False)["input_ids"])).strip()

def build_trace(sents, revealed):
    return " ".join(s if i in revealed else filler(s) for i, s in enumerate(sents))

@torch.no_grad()
def tool_dist(messages, trace_text, scoring=None):
    head, term = call_text(trace_text)
    pre = prompt_prefix(messages)
    if pre.rstrip().endswith("<think>") and head.startswith("<think>"):
        head = head[len("<think>"):]          # template already opened the think block
    base = pre + head
    seqs = [tok(base + n + term, add_special_tokens=False)["input_ids"] for n in NAMES]
    lcp = min(len(s) for s in seqs)
    for i in range(lcp):
        if any(s[i] != seqs[0][i] for s in seqs):
            lcp = i; break
    scores = []
    if (scoring or args.scoring) == "full":
        for s in seqs:
            x = torch.tensor([s], device=dev)
            keep = len(s) - lcp + 1
            logits = model(x, use_cache=False, logits_to_keep=keep).logits[0].float()
            lps = F.log_softmax(logits, -1)          # row j predicts token s[lcp + j]
            scores.append(sum(lps[j, s[lcp + j]].item() for j in range(len(s) - lcp)))
    else:
        out = model(torch.tensor([seqs[0][:lcp]], device=dev), use_cache=True, logits_to_keep=1)
        first = F.log_softmax(out.logits[0, -1].float(), -1)
        for s in seqs:
            rest = s[lcp:]
            lp = first[rest[0]].item()
            if len(rest) > 1:
                pkv = copy.deepcopy(out.past_key_values)
                o2 = model(torch.tensor([rest[:-1]], device=dev), past_key_values=pkv, use_cache=True)
                lps = F.log_softmax(o2.logits[0].float(), -1)
                lp += sum(lps[j, rest[j + 1]].item() for j in range(len(rest) - 1))
            scores.append(lp)
        del out
    return torch.log_softmax(torch.tensor(scores), 0), lcp

def marg(lp, g):
    o = torch.cat([lp[:g], lp[g + 1:]])
    return round(float(lp[g] - o.max()), 4)

def kl(p_log, q_log):
    return float((p_log.exp() * (p_log - q_log)).sum())

if args.check:
    pt = POINTS[0]
    print("=== rendered prompt tail ===\n" + prompt_prefix(pt["messages"])[-1500:])
    head, term = call_text("TRACE")
    print("=== scoring string tail ===\n" + (prompt_prefix(pt["messages"]) + head + NAMES[0] + term)[-300:])
    lp, lcp = tool_dist(pt["messages"], "")
    print("no-trace dist:", {NAMES[i]: round(lp[i].exp().item(), 3) for i in range(len(NAMES))}, "gold:", pt["gold"])
    for q in POINTS[:3]:
        t1 = time.time(); a, _ = tool_dist(q["messages"], "", "cached"); t2 = time.time()
        b, _ = tool_dist(q["messages"], "", "full"); t3 = time.time()
        print(f"[cached-vs-full] {q['id']} max|dP|={float((a.exp()-b.exp()).abs().max()):.4f} cached {t2-t1:.1f}s full {t3-t2:.1f}s", flush=True)

# ---------------- screening ----------------
if args.max_margin > 0 and args.stage in ("trace", "all"):
    srows = []
    for pt in POINTS:
        g0 = NAMES.index(pt["gold"])
        lp0, _ = tool_dist(pt["messages"], "")
        srows.append(dict(id=pt["id"], gold=pt["gold"], p_none=round(lp0[g0].exp().item(), 5),
                          margin_none=marg(lp0, g0), argmax_none=NAMES[int(lp0.argmax())]))
    with open(os.path.join(args.out, "screen.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(srows[0])); w.writeheader(); w.writerows(srows)
    keep = {r["id"] for r in srows if r["margin_none"] <= args.max_margin}
    print(f"[screen] {len(srows)} points; no-trace argmax==gold for "
          f"{sum(r['argmax_none'] == r['gold'] for r in srows)}; keeping {len(keep)} with margin <= {args.max_margin}", flush=True)
    POINTS = [pt for pt in POINTS if pt["id"] in keep]

trace_path = os.path.join(args.out, "traces.jsonl")
if args.stage in ("trace", "all"):
    with open(trace_path, "w") as f:
        for pt in POINTS:
            t1 = time.time()
            r = gen_trace(pt)
            f.write(json.dumps(r) + "\n"); f.flush()
            print(f"[trace] {r['id']:<26} gold={r['gold']:<30} pred={r['pred']} ok={r['ok']} "
                  f"trace_chars={len(r['trace'] or '')} {time.time()-t1:.0f}s", flush=True)
            if args.check:
                print("   raw head:", repr(r["raw"][:300]), "\n   raw tail:", repr(r["raw"][-300:]), flush=True)
    if args.check:
        raise SystemExit(0)

if args.stage in ("unmask", "all"):
    traces = [json.loads(l) for l in open(trace_path)]
    by_id = {pt["id"]: pt for pt in POINTS}
    rows = []
    for tr in traces:
        if not tr["ok"] or tr["id"] not in by_id:
            print(f"[skip] {tr['id']} pred={tr['pred']} gold={tr['gold']}"); continue
        pt = by_id[tr["id"]]
        sents = split_sents(strip_tool_names(tr["trace"]))
        n = len(sents)
        if n == 0:
            continue
        g = NAMES.index(tr["gold"])
        full_lp, _ = tool_dist(pt["messages"], " ".join(sents))
        orders = {"backward": list(range(n - 1, -1, -1)), "forward": list(range(n))}
        for s in range(args.seeds):
            perm = list(range(n)); random.Random(s).shuffle(perm)
            orders[f"random{s}"] = perm
        t1 = time.time()
        KS = sorted({round(i * n / args.max_steps) for i in range(args.max_steps + 1)}) if args.max_steps and n > args.max_steps else list(range(n + 1))
        for oname, seq in orders.items():
            for k in KS:
                if oname != "backward" and k in (0, n):
                    continue
                lp, ntok = tool_dist(pt["messages"], build_trace(sents, set(seq[:k])))
                rows.append(dict(id=tr["id"], gold=tr["gold"], order=oname.rstrip("0123456789"),
                                 seed=oname[len("random"):] if oname.startswith("random") else "",
                                 k=k, n=n, frac=round(k / n, 4), p_gold=round(lp[g].exp().item(), 5),
                                 margin=marg(lp, g), kl_vs_full=round(kl(full_lp, lp), 5),
                                 argmax=NAMES[int(lp.argmax())], n_tok=ntok))
        lp, ntok = tool_dist(pt["messages"], "")
        rows.append(dict(id=tr["id"], gold=tr["gold"], order="no_trace", seed="", k=0, n=n, frac=0.0,
                         p_gold=round(lp[g].exp().item(), 5), margin=marg(lp, g), kl_vs_full=round(kl(full_lp, lp), 5),
                         argmax=NAMES[int(lp.argmax())], n_tok=ntok))
        with open(os.path.join(args.out, "unmask.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print(f"[unmask] {tr['id']:<26} n_sents={n:<3} P_full={full_lp[g].exp():.3f} "
              f"P_notrace={lp[g].exp():.3f} {time.time()-t1:.0f}s", flush=True)
    print(f"done in {time.time()-t0:.0f}s")
