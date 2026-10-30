import json
from pathlib import Path
from collections import Counter

REPO = Path(__file__).resolve().parents[1]
f = REPO / "vendor" / "tau2-bench" / "data" / "tau2" / "domains" / "airline" / "tasks.json"
tasks = json.loads(f.read_text())

req_counter = Counter()
action_count = Counter()
examples = []
for t in tasks:
    crit = t.get("evaluation_criteria") or {}
    actions = crit.get("actions") or []
    action_count[len(actions)] += 1
    for a in actions:
        req_counter[a.get("requestor")] += 1
        if len(examples) < 20:
            examples.append((t["id"], a.get("requestor"), a.get("name")))

print("action list length distribution:", dict(action_count))
print("requestor distribution:", dict(req_counter))
print("\nfirst 20 (task_id, requestor, name):")
for e in examples:
    print("  ", e)

# Show full eval criteria for a task that has any actions
for t in tasks:
    crit = t.get("evaluation_criteria") or {}
    actions = crit.get("actions") or []
    if actions:
        print(f"\n=== task {t['id']} full actions ===")
        print(json.dumps(actions, indent=2))
        print("reward_basis:", crit.get("reward_basis"))
        break
