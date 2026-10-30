"""Inspect airline tasks for multi-step ground-truth assistant action sequences.

We want tasks where evaluation_criteria.actions contains >=2 assistant actions,
so we can build decision points at steps 2..N (each preceded by a real tool result).
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
f = REPO / "vendor" / "tau2-bench" / "data" / "tau2" / "domains" / "airline" / "tasks.json"
tasks = json.loads(f.read_text())
print(f"total tasks: {len(tasks)}")

usable = []
for t in tasks:
    crit = t.get("evaluation_criteria") or {}
    actions = crit.get("actions") or []
    asst = [a for a in actions if a.get("requestor") == "assistant"]
    if len(asst) >= 2:
        names = [a["name"] for a in asst]
        usable.append((t["id"], len(asst), names))

print(f"tasks with >=2 assistant actions: {len(usable)}")
print(f"total decision points (steps 2..N) across those: {sum(n-1 for _, n, _ in usable)}")
print("\nfirst 15:")
for tid, n, names in usable[:15]:
    print(f"  task {tid}: {n} asst actions -> {names}")

# distinct action tool names
from collections import Counter
c = Counter()
for _, _, names in usable:
    c.update(names)
print("\nassistant action tool frequency:")
for k, v in c.most_common():
    print(f"  {k}: {v}")
