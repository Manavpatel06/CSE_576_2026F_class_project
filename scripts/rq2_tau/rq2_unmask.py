"""RQ2 pilot: backward unmasking of the reasoning trace at a tool-call decision point.

Step 1 (--stage trace): for each decision point, let the model think (Qwen3 thinking mode)
  and pick a tool. Keep points where it picked the gold tool. Save the trace.
Step 2 (--stage unmask): strip tool names from the trace, split into sentences, and reveal
  k = 0..n sentences in three orders (backward = from the end, forward = from the start,
  random). Hidden sentences are replaced by length-matched filler so token count and
  positions stay fixed. For each condition, prefill the trace and read
  P(tool name) over all tools at the '<tool_call>{"name": "' position.
Outputs CSV rows: id, order, seed, k, n, frac, p_gold, kl_vs_full, argmax, n_tok.
"""
import argparse, copy, csv, json, math, os, random, re, time
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer

p = argparse.ArgumentParser()
p.add_argument("--model", default="Qwen/Qwen3-14B")
p.add_argument("--stage", choices=["trace", "unmask", "all"], default="all")
p.add_argument("--points", default="decision_points.jsonl")
p.add_argument("--tools", default="airline_tools.json")
p.add_argument("--policy", default="airline_policy.md")
p.add_argument("--out", default="out")
p.add_argument("--max_new", type=int, default=1536)
p.add_argument("--limit", type=int, default=0)
p.add_argument("--seeds", type=int, default=3, help="random-order permutations per point")
p.add_argument("--max_margin", type=float, default=0.0, help="if >0: screen with no-trace margin, keep only points with margin <= this")
p.add_argument("--max_steps", type=int, default=0, help="if >0 and trace longer: reveal in this many even steps")
args = p.parse_args()
os.makedirs(args.out, exist_ok=True)

dev = "cuda" if torch.cuda.is_available() else "cpu"
dtype = torch.bfloat16 if dev == "cuda" else torch.float32
t0 = time.time()
tok = AutoTokenizer.from_pretrained(args.model)
model = AutoModelForCausalLM.from_pretrained(args.model, dtype=dtype, device_map=dev).eval()
print(f"loaded {args.model} on {dev} in {time.time()-t0:.0f}s", flush=True)

TOOLS = json.load(open(args.tools))
NAMES = [t["function"]["name"] for t in TOOLS]
POLICY = open(args.policy).read()
POINTS = [json.loads(l) for l in open(args.points)]
if args.limit:
    POINTS = POINTS[: args.limit]


def prompt_prefix(messages):
    msgs = [{"role": "system", "content": POLICY}] + messages
    return tok.apply_chat_template(msgs, tools=TOOLS, tokenize=False,
                                   add_generation_prompt=True, enable_thinking=True)


# ---------------- stage 1: generate traces ----------------
def gen_trace(pt):
    text = prompt_prefix(pt["messages"])
    ids = tok(text, return_tensors="pt").to(dev)
    with torch.no_grad():
        out = model.generate(**ids, max_new_tokens=args.max_new, do_sample=False)
    gen = tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=False)
    m = re.search(r"<think>(.*?)</think>", gen, re.S)
    trace = m.group(1).strip() if m else None
    call = re.search(r'<tool_call>\s*\{\s*"name"\s*:\s*"([^"]+)"', gen)
    pred = call.group(1) if call else None
    return dict(id=pt["id"], gold=pt["gold"], pred=pred, ok=(pred == pt["gold"] and trace is not None),
                trace=trace, raw=gen)


# ---------------- stage 2: unmasking ----------------
def strip_tool_names(trace):
    """Venkatesh's rule: remove tool names (and spaced variants) so the model can't copy them."""
    out = trace
    for n in sorted(NAMES, key=len, reverse=True):
        for v in {n, n.replace("_", " "), n.replace("_", "-")}:
            out = re.sub(re.escape(v), "[TOOL]", out, flags=re.I)
    out = re.sub(r"`\[TOOL\]`", "[TOOL]", out)
    return out


def split_sents(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [s.strip() for s in parts if s.strip()]


FILL = " ..."


def filler(s):
    n = len(tok(s, add_special_tokens=False)["input_ids"])
    return (FILL * n).strip()


def build_trace(sents, revealed):
    return " ".join(s if i in revealed else filler(s) for i, s in enumerate(sents))


CAND = [tok(n + '"', add_special_tokens=False)["input_ids"] for n in NAMES]


@torch.no_grad()
def tool_dist(messages, trace_text):
    prefix = prompt_prefix(messages) + "<think>\n" + trace_text + "\n</think>\n\n<tool_call>\n{\"name\": \""
    ids = tok(prefix, return_tensors="pt", add_special_tokens=False)["input_ids"].to(dev)
    out = model(ids, use_cache=True, logits_to_keep=1)
    last = F.log_softmax(out.logits[0, -1].float(), -1)
    scores = []
    for c in CAND:
        lp = last[c[0]].item()
        if len(c) > 1:
            pkv = copy.deepcopy(out.past_key_values)
            o2 = model(torch.tensor([c[:-1]], device=dev), past_key_values=pkv, use_cache=True)
            lps = F.log_softmax(o2.logits[0].float(), -1)
            lp += sum(lps[j, c[j + 1]].item() for j in range(len(c) - 1))
        scores.append(lp)
    logp = torch.log_softmax(torch.tensor(scores), 0)  # renormalise over the tool set
    return logp, ids.shape[1]


def marg(lp, g):  # log-odds margin: gold vs best other tool
    o = torch.cat([lp[:g], lp[g + 1:]])
    return round(float(lp[g] - o.max()), 4)


def kl(p_log, q_log):  # D_KL(p || q)
    return float((p_log.exp() * (p_log - q_log)).sum())



# ---------------- optional screening: no-trace margin on every point ----------------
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
            print(f"[trace] {r['id']:<26} gold={r['gold']:<30} pred={r['pred']} "
                  f"ok={r['ok']} trace_chars={len(r['trace'] or '')} {time.time()-t1:.0f}s", flush=True)

if args.stage in ("unmask", "all"):
    traces = [json.loads(l) for l in open(trace_path)]
    by_id = {pt["id"]: pt for pt in POINTS}
    rows = []
    for tr in traces:
        if not tr["ok"]:
            print(f"[skip] {tr['id']} pred={tr['pred']} gold={tr['gold']}")
            continue
        pt = by_id[tr["id"]]
        sents = split_sents(strip_tool_names(tr["trace"]))
        n = len(sents)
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
                    continue  # identical to backward k=0 (all filler) and k=n (full)
                lp, ntok = tool_dist(pt["messages"], build_trace(sents, set(seq[:k])))
                rows.append(dict(id=tr["id"], gold=tr["gold"], order=oname.rstrip("0123456789"),
                                 seed=oname[len("random"):] if oname.startswith("random") else "",
                                 k=k, n=n, frac=round(k / n, 4) if n else 1.0,
                                 p_gold=round(lp[g].exp().item(), 5),  margin=marg(lp, g),
                                 kl_vs_full=round(kl(full_lp, lp), 5),
                                 argmax=NAMES[int(lp.argmax())], n_tok=ntok))
        # no-trace baseline (empty think block)
        lp, ntok = tool_dist(pt["messages"], "")
        rows.append(dict(id=tr["id"], gold=tr["gold"], order="no_trace", seed="", k=0, n=n, frac=0.0,
                         p_gold=round(lp[g].exp().item(), 5),  margin=marg(lp, g), kl_vs_full=round(kl(full_lp, lp), 5),
                         argmax=NAMES[int(lp.argmax())], n_tok=ntok))
        with open(os.path.join(args.out, "unmask.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print(f"[unmask] {tr['id']:<26} n_sents={n:<3} P_full={full_lp[g].exp():.3f} "
              f"P_filler={[r for r in rows if r['id']==tr['id'] and r['order']=='backward' and r['k']==0][0]['p_gold']:.3f} "
              f"P_notrace={lp[g].exp():.3f} {time.time()-t1:.0f}s", flush=True)
    with open(os.path.join(args.out, "unmask.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    # quick summary: mean P(gold) at revealed-fraction bins per order
    print("\nmean P(gold) by fraction of trace revealed")
    bins = [0.0, 0.25, 0.5, 0.75, 1.0]
    print("order     " + "".join(f"{b:>8}" for b in bins))
    for o in ["backward", "forward", "random"]:
        line = []
        for b in bins:
            vals = []
            for i in {r["id"] for r in rows}:
                rs = [r for r in rows if r["id"] == i and (r["order"] == o or (r["order"] == "backward" and r["k"] in (0, r["n"])))]
                if rs:
                    best = min(rs, key=lambda r: abs(r["frac"] - b))
                    vals.append(best["p_gold"])
            line.append(sum(vals) / len(vals) if vals else float("nan"))
        print(f"{o:<10}" + "".join(f"{v:8.3f}" for v in line))
    nt = [r["p_gold"] for r in rows if r["order"] == "no_trace"]
    print(f"no_trace  {sum(nt)/len(nt):8.3f}")
print(f"done in {time.time()-t0:.0f}s")
