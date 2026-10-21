"""Build RQ2 decision-point snapshots from the real tau2/tau3 airline benchmark.

Run with the benchmark's own venv (vendor/tau2-bench/.venv/bin/python), CPU only.
For every base-split airline task that has ground-truth actions, replay the gold
actions in a fresh airline environment. Decision point k = (scenario, gold actions
1..k-1 with their REAL tool outputs) -> gold action k.

Writes: tau_snapshots.jsonl, tau_tools.json, tau_policy.md
"""
import json, sys
from tau2.domains.airline.environment import get_environment, get_tasks

out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
env0 = get_environment()
json.dump([t.openai_schema for t in env0.get_tools()], open(f"{out_dir}/tau_tools.json", "w"), indent=1)
open(f"{out_dir}/tau_policy.md", "w").write(env0.get_policy())

n_tasks = n_pts = 0
with open(f"{out_dir}/tau_snapshots.jsonl", "w") as f:
    for task in get_tasks("base"):
        actions = task.evaluation_criteria.actions if task.evaluation_criteria else None
        if not actions:
            continue
        n_tasks += 1
        env = get_environment()  # fresh DB per task
        instr = task.user_scenario.instructions
        scenario = {k: getattr(instr, k, None) for k in ("reason_for_call", "known_info", "unknown_info", "task_instructions")}
        prefix = []
        for k, act in enumerate(actions):
            f.write(json.dumps(dict(id=f"t{task.id}_a{k}", task_id=task.id, k=k, n_actions=len(actions),
                                    gold=act.name, gold_args=act.arguments,
                                    mutating=bool(env._is_mutating_tool(act.name)),
                                    scenario=scenario, prefix=list(prefix))) + "\n")
            n_pts += 1
            try:
                res = env.to_json_str(env.use_tool(act.name, **act.arguments))
            except Exception as e:  # tool errors are part of the real trajectory
                res = f"Error: {e}"
            prefix.append(dict(name=act.name, arguments=act.arguments, result=res))
print(f"{n_tasks} tasks, {n_pts} decision points -> {out_dir}")
