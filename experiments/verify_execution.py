"""Verify: (a) ground-truth action IDs exist in the default airline DB,
(b) executing those actions returns real results, (c) task initial_state presence.
"""
import sys, os, json
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "vendor" / "tau2-bench" / "src"))
os.environ["TAU2_DATA_DIR"] = str(REPO / "vendor" / "tau2-bench" / "data")
from tau2.domains.airline.environment import get_environment
from tau2.data_model.message import ToolCall
import uuid

tasks = json.loads((REPO / "vendor/tau2-bench/data/tau2/domains/airline/tasks.json").read_text())
by_id = {t["id"]: t for t in tasks}

# how many tasks have initial_state?
n_is = sum(1 for t in tasks if t.get("initial_state"))
print(f"tasks with initial_state: {n_is}/{len(tasks)}")

for tid in ["1", "7"]:
    t = by_id[tid]
    env = get_environment()
    print(f"\n=== task {tid} ===")
    for a in (t["evaluation_criteria"] or {}).get("actions", []):
        tc = ToolCall(id=f"c{uuid.uuid4().hex[:6]}", name=a["name"], arguments=a["arguments"], requestor="assistant")
        res = env.get_response(tc)
        print(f"  {a['name']}({a['arguments']}) error={res.error} -> {res.content[:150]!r}")
