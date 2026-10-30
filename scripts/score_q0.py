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

# Minimal tool schemas — names extracted from saved simulations.
# Parameter schemas are empty; the model fills arguments from context.
# We only need the tool names to enable tool-calling mode.
TOOL_NAMES = [
    "book_reservation", "cancel_reservation", "get_cancellation_policy",
    "get_flight_status", "get_reservation_details", "get_user_details",
    "search_direct_flight", "search_onestop_flight", "send_certificate",
    "transfer_to_human_agents", "update_reservation_baggages",
    "update_reservation_flights", "update_reservation_passengers",
]
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": name.replace("_", " "),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    }
    for name in TOOL_NAMES
]

d = json.load(open(RESULTS))
sims = d["simulations"]

# pass rate per task
runs = defaultdict(list)
for s in sims:
    r = (s.get("reward_info") or {}).get("reward")
    runs[str(s["task_id"])].append(r)
pass_rate = {t: sum(1 for r in rs if r and r >= 0.999) / len(rs)
             for t, rs in runs.items()}

# acceptable first tool: most common first tool in passing runs
def first_tool_saved(s):
    for m in s["messages"]:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            return m["tool_calls"][0]["name"]
    return None

acceptable = {}
for tid in TASK_IDS:
    passing = [s for s in sims
               if str(s["task_id"]) == str(tid)
               and (s.get("reward_info") or {}).get("reward", 0) >= 0.999]
    if passing:
        tools = [t for t in (first_tool_saved(s) for s in passing) if t]
        if tools:
            acceptable[tid] = Counter(tools).most_common(1)[0][0]

print("acceptable first tools:", acceptable)

# get prefix for a task from trial 0
# include system prompt (policy) as a system message
def get_prefix(tid):
    for s in sims:
        if str(s["task_id"]) == str(tid) and s["trial"] == 0:
            prefix = []
            # add policy as system message if present
            policy = s.get("policy")
            if policy:
                prefix.append({"role": "system", "content": policy})
            for m in s["messages"]:
                role = m.get("role")
                # stop before the first assistant tool call
                if role == "assistant" and m.get("tool_calls"):
                    break
                if role in ("user", "assistant"):
                    content = m.get("content") or ""
                    # strip <think> blocks from the prefix
                    import re
                    content = re.sub(r"<think>.*?</think>", "", content,
                                     flags=re.DOTALL).strip()
                    if content:
                        prefix.append({"role": role, "content": content})
            return prefix
    return None

client = OpenAI(
    base_url=os.environ.get("OPENAI_API_BASE", "http://localhost:8000/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "dummy"),
)

print(f"\n{'task':>6} {'pass_rate':>10} {'q0':>8} {'acceptable_tool':<35} {'sample_counts'}")
print("-" * 90)

results = []
for tid in TASK_IDS:
    prefix = get_prefix(tid)
    if not prefix:
        print(f"{tid:>6}   no prefix found")
        continue

    sampled_tools = []
    for _ in range(N_SAMPLES):
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=prefix,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=300,
                temperature=1.0,
            )
            msg = resp.choices[0].message
            tc = getattr(msg, "tool_calls", None)
            if tc:
                sampled_tools.append(tc[0].function.name)
            else:
                sampled_tools.append("__no_tool__")
        except Exception as e:
            sampled_tools.append(f"__error__:{e}")

    counts = Counter(sampled_tools)
    acc = acceptable.get(tid, "?")
    q0 = counts.get(acc, 0) / N_SAMPLES if acc != "?" else 0.0
    pr = pass_rate.get(str(tid), 0)
    results.append({"task_id": tid, "pass_rate": pr, "q0": q0,
                    "acceptable": acc, "counts": dict(counts)})
    print(f"{tid:>6} {pr:>10.2f} {q0:>8.2f} {str(acc):<35} {dict(counts)}")

out = "reports/q0_vs_passrate.json"
os.makedirs("reports", exist_ok=True)
json.dump(results, open(out, "w"), indent=2)
print(f"\nwrote {out}")
