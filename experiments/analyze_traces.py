"""Analyze existing tau2 traces for reusable decision points.

A decision point = an assistant message with >=1 tool call whose immediately
preceding message is a tool result. The context is the message history up to
(and including) that tool result; the label is the tool the agent selected next.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SIMS = REPO / "vendor" / "tau2-bench" / "data" / "simulations"

total_dps = 0
for d in sorted(SIMS.iterdir()):
    f = d / "results.json"
    if not f.exists():
        continue
    data = json.loads(f.read_text())
    print(f"=== {d.name}: {len(data.get('simulations', []))} simulations ===")
    for sim in data.get("simulations", []):
        msgs = sim.get("messages") or []
        reward = (sim.get("reward_info") or {}).get("reward")
        n_toolcalls = sum(1 for m in msgs if m.get("role") == "assistant" and m.get("tool_calls"))
        dps = []
        for i, m in enumerate(msgs):
            if m.get("role") == "assistant" and m.get("tool_calls"):
                if i > 0 and msgs[i - 1].get("role") == "tool":
                    dps.append((i, m["tool_calls"][0]["name"], msgs[i - 1].get("id")))
        print(f"  task {sim.get('task_id')}: reward={reward} msgs={len(msgs)} toolcalls={n_toolcalls} decision_points={len(dps)}")
        for i, name, prev_id in dps:
            print(f"    dp@{i}: next_tool={name} prev_tool_msg_id={prev_id}")
        total_dps += len(dps)

print(f"\nTOTAL decision points across all traces: {total_dps}")
