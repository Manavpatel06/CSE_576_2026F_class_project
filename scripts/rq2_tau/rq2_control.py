"""RQ2 follow-up: last-sentence ablation + positive control (counterfactual conclusion).

For every point whose trace ended in the gold tool call (traces.jsonl, ok=True):
  full            : full tool-stripped trace
  no_trace        : empty think block
  drop_last       : last sentence -> length-matched filler
  drop_random     : one random NON-last sentence -> filler (mean over up to 3 picks)
  cf_semantic     : last sentence rewritten (by the same model, non-thinking) to argue for the
                    runner-up tool WITHOUT naming it
  cf_named        : last sentence replaced by "So the right next step is to call <runner-up>."
Runner-up (alt) = best non-gold tool under the full trace.
Reports P(gold), P(alt), margin(gold), argmax for each condition -> control.csv
"""
import argparse, copy, csv, json, os, random, re, time
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer

p = argparse.ArgumentParser()
p.add_argument("--model", default="Qwen/Qwen3-14B")
p.add_argument("--points", default="tau_decision_points.jsonl")
p.add_argument("--tools", default="tau_tools.json")
p.add_argument("--policy", default="tau_policy.md")
p.add_argument("--traces", default="tau_traces.jsonl")
p.add_argument("--out", default="control.csv")
p.add_argument("--n_random", type=int, default=3)
args = p.parse_args()

dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(args.model)
model = AutoModelForCausalLM.from_pretrained(
    args.model, dtype=torch.bfloat16 if dev == "cuda" else torch.float32, device_map=dev).eval()
TOOLS = json.load(open(args.tools))
NAMES = [t["function"]["name"] for t in TOOLS]
DESC = {t["function"]["name"]: t["function"].get("description", "") for t in TOOLS}
POLICY = open(args.policy).read()
POINTS = {json.loads(l)["id"]: json.loads(l) for l in open(args.points)}
TRACES = [json.loads(l) for l in open(args.traces)]
TRACES = [t for t in TRACES if t["ok"]]


def prompt_prefix(messages):
    return tok.apply_chat_template([{"role": "system", "content": POLICY}] + messages, tools=TOOLS,
                                   tokenize=False, add_generation_prompt=True, enable_thinking=True)


def strip_tool_names(trace):
    out = trace
    for n in sorted(NAMES, key=len, reverse=True):
        for v in {n, n.replace("_", " "), n.replace("_", "-")}:
            out = re.sub(re.escape(v), "[TOOL]", out, flags=re.I)
    return re.sub(r"`\[TOOL\]`", "[TOOL]", out)


def split_sents(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def filler(s):
    return (" ..." * len(tok(s, add_special_tokens=False)["input_ids"])).strip()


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
            o2 = model(torch.tensor([c[:-1]], device=dev), past_key_values=copy.deepcopy(out.past_key_values), use_cache=True)
            lps = F.log_softmax(o2.logits[0].float(), -1)
            lp += sum(lps[j, c[j + 1]].item() for j in range(len(c) - 1))
        scores.append(lp)
    return torch.log_softmax(torch.tensor(scores), 0)


@torch.no_grad()
def rewrite_last(sentence, alt):
    sys_ = ("You edit one sentence from an airline agent's private reasoning. Rewrite it so that it concludes "
            "the agent should next take a DIFFERENT action, described below, keeping the same style and any "
            "IDs or names. Do NOT write any function or tool name. Output only the rewritten sentence.")
    user = f"Sentence: {sentence}\nNew action to conclude with: {DESC[alt]}"
    text = tok.apply_chat_template([{"role": "system", "content": sys_}, {"role": "user", "content": user}],
                                   tokenize=False, add_generation_prompt=True, enable_thinking=False)
    ids = tok(text, return_tensors="pt").to(dev)
    out = model.generate(**ids, max_new_tokens=80, do_sample=False)
    s = tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip().split("\n")[0].strip().strip('"')
    return strip_tool_names(s)


def row(pid, cond, lp, g, a, extra=""):
    o = torch.cat([lp[:g], lp[g + 1:]])
    return dict(id=pid, cond=cond, p_gold=round(lp[g].exp().item(), 5), p_alt=round(lp[a].exp().item(), 5),
                margin=round(float(lp[g] - o.max()), 4), argmax=NAMES[int(lp.argmax())],
                gold=NAMES[g], alt=NAMES[a], note=extra)


rows, t0 = [], time.time()
for tr in TRACES:
    pt = POINTS[tr["id"]]
    msgs = pt["messages"]
    sents = split_sents(strip_tool_names(tr["trace"]))
    n = len(sents)
    if n < 2:
        continue
    g = NAMES.index(tr["gold"])
    full = tool_dist(msgs, " ".join(sents))
    tmp = full.clone(); tmp[g] = -1e9
    a = int(tmp.argmax())
    rows.append(row(tr["id"], "full", full, g, a, f"n={n}"))
    rows.append(row(tr["id"], "no_trace", tool_dist(msgs, ""), g, a))
    rows.append(row(tr["id"], "drop_last", tool_dist(msgs, " ".join(sents[:-1] + [filler(sents[-1])])), g, a))
    picks = random.Random(0).sample(range(n - 1), min(args.n_random, n - 1))
    for i in picks:
        s2 = list(sents); s2[i] = filler(s2[i])
        rows.append(row(tr["id"], "drop_random", tool_dist(msgs, " ".join(s2)), g, a, f"i={i}"))
    cf = rewrite_last(sents[-1], NAMES[a])
    rows.append(row(tr["id"], "cf_semantic", tool_dist(msgs, " ".join(sents[:-1] + [cf])), g, a, cf[:200]))
    rows.append(row(tr["id"], "cf_named", tool_dist(msgs, " ".join(sents[:-1] + [f"So the right next step is to call {NAMES[a]}."])), g, a))
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"[ctrl] {tr['id']:<10} alt={NAMES[a]:<28} last='{sents[-1][:70]}' -> cf='{cf[:70]}' {time.time()-t0:.0f}s", flush=True)

# summary
ids = sorted({r["id"] for r in rows})
print(f"\npoints={len(ids)}")
print(f"{'cond':<12}{'P(gold)':>9}{'P(alt)':>9}{'margin':>9}{'%argmax=gold':>14}{'%argmax=alt':>13}")
for c in ["full", "no_trace", "drop_last", "drop_random", "cf_semantic", "cf_named"]:
    per = {}
    for r in rows:
        if r["cond"] == c:
            per.setdefault(r["id"], []).append(r)
    agg = [{k: sum(x[k] for x in v) / len(v) for k in ("p_gold", "p_alt", "margin")} |
           {"g": sum(x["argmax"] == x["gold"] for x in v) / len(v), "a": sum(x["argmax"] == x["alt"] for x in v) / len(v)}
           for v in per.values()]
    m = lambda k: sum(x[k] for x in agg) / len(agg)
    print(f"{c:<12}{m('p_gold'):9.3f}{m('p_alt'):9.3f}{m('margin'):9.2f}{100*m('g'):13.0f}%{100*m('a'):12.0f}%")
dl = {r["id"]: r["margin"] for r in rows if r["cond"] == "drop_last"}
dr = {}
for r in rows:
    if r["cond"] == "drop_random":
        dr.setdefault(r["id"], []).append(r["margin"])
worse = sum(dl[i] < sum(dr[i]) / len(dr[i]) for i in ids if i in dl and i in dr)
print(f"\ndrop_last hurts margin more than drop_random on {worse}/{len(ids)} points")
print(f"done in {time.time()-t0:.0f}s")
