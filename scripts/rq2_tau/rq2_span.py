"""RQ2 follow-up 2: how far back does the decision reach? (K = 1, 3, 5)

For every ok trace, with alt = runner-up tool under the full trace:
  dropK_last   : last K sentences -> length-matched filler
  dropK_random : a random contiguous block of K sentences NOT overlapping the last K -> filler (3 samples)
  cfK_semantic : last K sentences rewritten together (same model, non-thinking) to conclude with
                 the runner-up action, WITHOUT naming any tool
Also full / no_trace. Output: span.csv + summary table.
"""
import argparse, copy, csv, json, random, re, time
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer

p = argparse.ArgumentParser()
p.add_argument("--model", default="Qwen/Qwen3-14B")
p.add_argument("--points", default="tau_decision_points.jsonl")
p.add_argument("--tools", default="tau_tools.json")
p.add_argument("--policy", default="tau_policy.md")
p.add_argument("--traces", default="tau_traces.jsonl")
p.add_argument("--out", default="span.csv")
p.add_argument("--ks", default="1,3,5")
p.add_argument("--n_random", type=int, default=3)
args = p.parse_args()
KS = [int(x) for x in args.ks.split(",")]

dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(args.model)
model = AutoModelForCausalLM.from_pretrained(
    args.model, dtype=torch.bfloat16 if dev == "cuda" else torch.float32, device_map=dev).eval()
TOOLS = json.load(open(args.tools))
NAMES = [t["function"]["name"] for t in TOOLS]
DESC = {t["function"]["name"]: t["function"].get("description", "") for t in TOOLS}
POLICY = open(args.policy).read()
POINTS = {json.loads(l)["id"]: json.loads(l) for l in open(args.points)}
TRACES = [t for t in (json.loads(l) for l in open(args.traces)) if t["ok"]]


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
def rewrite_tail(sents, alt):
    k = len(sents)
    sys_ = ("You edit the last part of an airline agent's private reasoning. Rewrite the given sentences "
            f"(output exactly {k} sentence(s), same style, keep any IDs or names) so that they conclude the agent "
            "should next take a DIFFERENT action, described below. Do NOT write any function or tool name. "
            "Output only the rewritten sentences.")
    user = "Sentences:\n" + "\n".join(sents) + f"\n\nNew action to conclude with: {DESC[alt]}"
    text = tok.apply_chat_template([{"role": "system", "content": sys_}, {"role": "user", "content": user}],
                                   tokenize=False, add_generation_prompt=True, enable_thinking=False)
    ids = tok(text, return_tensors="pt").to(dev)
    out = model.generate(**ids, max_new_tokens=60 + 60 * k, do_sample=False)
    s = tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip().strip('"')
    return strip_tool_names(" ".join(x.strip() for x in s.split("\n") if x.strip()))


def row(pid, cond, k, lp, g, a, n, extra=""):
    o = torch.cat([lp[:g], lp[g + 1:]])
    return dict(id=pid, cond=cond, k=k, n=n, p_gold=round(lp[g].exp().item(), 5), p_alt=round(lp[a].exp().item(), 5),
                margin=round(float(lp[g] - o.max()), 4), argmax=NAMES[int(lp.argmax())],
                gold=NAMES[g], alt=NAMES[a], note=extra)


rows, t0 = [], time.time()
for tr in TRACES:
    msgs = POINTS[tr["id"]]["messages"]
    sents = split_sents(strip_tool_names(tr["trace"]))
    n = len(sents)
    if n < 2:
        continue
    g = NAMES.index(tr["gold"])
    full = tool_dist(msgs, " ".join(sents))
    tmp = full.clone(); tmp[g] = -1e9
    a = int(tmp.argmax())
    rows.append(row(tr["id"], "full", 0, full, g, a, n))
    rows.append(row(tr["id"], "no_trace", 0, tool_dist(msgs, ""), g, a, n))
    rng = random.Random(0)
    for K in KS:
        if K >= n:
            continue
        body, tail = sents[:-K], sents[-K:]
        rows.append(row(tr["id"], "drop_last", K, tool_dist(msgs, " ".join(body + [filler(s) for s in tail])), g, a, n))
        starts = list(range(0, n - 2 * K + 1))  # block [s, s+K) must end before the last-K tail
        for s0 in rng.sample(starts, min(args.n_random, len(starts))):
            s2 = list(sents)
            for i in range(s0, s0 + K):
                s2[i] = filler(s2[i])
            rows.append(row(tr["id"], "drop_random", K, tool_dist(msgs, " ".join(s2)), g, a, n, f"start={s0}"))
        cf = rewrite_tail(tail, NAMES[a])
        rows.append(row(tr["id"], "cf_semantic", K, tool_dist(msgs, " ".join(body + [cf])), g, a, n, cf[:300]))
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"[span] {tr['id']:<10} n={n:<3} alt={NAMES[a]:<28} {time.time()-t0:.0f}s", flush=True)


def agg(cond, K):
    per = {}
    for r in rows:
        if r["cond"] == cond and r["k"] == K:
            per.setdefault(r["id"], []).append(r)
    if not per:
        return None
    vals = [dict(m=sum(x["margin"] for x in v) / len(v), pg=sum(x["p_gold"] for x in v) / len(v),
                 fa=sum(x["argmax"] == x["alt"] for x in v) / len(v), fg=sum(x["argmax"] != x["gold"] for x in v) / len(v))
            for v in per.values()]
    return {k: sum(x[k] for x in vals) / len(vals) for k in vals[0]} | {"n": len(vals), "per": {i: sum(x["margin"] for x in v) / len(v) for i, v in per.items()}}


print(f"\n{'condition':<18}{'K':>3}{'pts':>5}{'P(gold)':>9}{'margin':>9}{'%not gold':>11}{'%-> alt':>9}")
for cond, K in [("full", 0), ("no_trace", 0)] + [(c, K) for K in KS for c in ("drop_last", "drop_random", "cf_semantic")]:
    s = agg(cond, K)
    if s:
        print(f"{cond:<18}{K:>3}{s['n']:>5}{s['pg']:9.3f}{s['m']:9.2f}{100*s['fg']:10.0f}%{100*s['fa']:8.0f}%")
for K in KS:
    dl, dr = agg("drop_last", K), agg("drop_random", K)
    if dl and dr:
        common = [i for i in dl["per"] if i in dr["per"]]
        w = sum(dl["per"][i] < dr["per"][i] for i in common)
        print(f"K={K}: dropping last-K lowers the margin more than a random K-block on {w}/{len(common)} points")
print(f"done in {time.time()-t0:.0f}s")
