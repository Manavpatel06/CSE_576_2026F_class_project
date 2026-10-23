#!/usr/bin/env python3
"""
Estimate q0 at the first decision point of chosen tasks.
Usage: python scripts/score_q0.py
Requires: OPENAI_API_BASE and OPENAI_API_KEY set, vLLM running.
"""
import json, os
from collections import Counter, defaultdict
from openai import OpenAI

SAVE_NAME = "ishita_airline_baseline_think"
RESULTS = f"vendor/tau2-bench/data/simulations/{SAVE_NAME}/results.json"
MODEL = "Qwen/Qwen3-14B"
N_SAMPLES = 20
TASK_IDS = [13, 40, 7, 11, 0, 1, 45]

d = json.load(open(RESULTS))
sims = d["simulations"]

# pass rate per task
runs = defaultdict(list)
for s in sims:
    r = (s.get("reward_info") or {}).get("reward")
    runs[str(s["task_id"])].append(r)
pass_rate = {t: sum(1 for r in rs if r and r >= 0.999) / len(rs)
             for t, rs in runs.items()}

# acceptable first tool per task: most common first tool in passing runs
def first_tool(s):
    for m in s["messages"]:
        if m.get("role") == "assistant":
            tc = m.get("tool_calls")
            if tc:
                return tc[0]["function"]["name"] if isinstance(tc[0], dict) \
                       else tc[0].function.name
    return None

acceptable = {}
for tid in TASK_IDS:
    passing = [s for s in sims
               if str(s["task_id"]) == str(tid)
               and (s.get("reward_info") or {}).get("reward", 0) >= 0.999]
    if passing:
        tools = [t for t in (first_tool(s) for s in passing) if t]
        if tools:
            acceptable[tid] = Counter(tools).most_common(1)[0][0]

print("acceptable first tools:", acceptable)

# get prefix for a task from trial 0
def get_prefix(tid):
    for s in sims:
        if str(s["task_id"]) == str(tid) and s["trial"] == 0:
            prefix = []
            for m in s["messages"]:
                if m.get("role") == "assistant" and m.get("tool_calls"):
                    break
                if m.get("role") in ("system", "user", "assistant"):
                    prefix.append({
                        "role": m["role"],
                        "content": m.get("content") or ""
                    })
            return prefix
    return None

client = OpenAI(
    base_url=os.environ.get("OPENAI_API_BASE", "http://localhost:8000/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "dummy"),
)

print(f"\n{'task':>6} {'pass_rate':>10} {'q0':>8} {'acceptable_tool':<30} {'sample_counts'}")
print("-" * 85)

results = []
for tid in TASK_IDS:
    prefix = get_prefix(tid)
    if not prefix:
        print(f"{tid:>6}   no prefix found")
        continue

    tools = []
    for _ in range(N_SAMPLES):
        resp = client.chat.completions.create(
            model=MODEL,
            messages=prefix,
            max_tokens=300,
            temperature=1.0,
        )
        msg = resp.choices[0].message
        tc = getattr(msg, "tool_calls", None)
        if tc:
            tools.append(tc[0].function.name)
        else:
            tools.append("__no_tool__")

    counts = Counter(tools)
    acc = acceptable.get(tid, "?")
    q0 = counts.get(acc, 0) / N_SAMPLES if acc != "?" else 0.0
    pr = pass_rate.get(str(tid), 0)
    results.append((tid, pr, q0))
    print(f"{tid:>6} {pr:>10.2f} {q0:>8.2f} {str(acc):<30} {dict(counts)}")

# save
out = "reports/q0_vs_passrate.json"
os.makedirs("reports", exist_ok=True)
json.dump([{"task_id": t, "pass_rate": p, "q0": q} for t, p, q in results], open(out, "w"), indent=2)
print(f"\nwrote {out}")
