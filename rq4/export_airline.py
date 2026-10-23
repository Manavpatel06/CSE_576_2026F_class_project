"""Export tau3-bench airline data for RQ4, with real tool outputs.

Run with the benchmark's own Python (no GPU, no model, no network):

    export TAU2_DATA_DIR=$PWD/vendor/tau2-bench/data
    vendor/tau2-bench/.venv/bin/python rq4/export_airline.py

For every airline task with ground-truth actions, this replays the actions in
order against a fresh environment and records each tool's real output. Those
outputs let build_snapshots.py freeze the conversation right before any
ground-truth tool call without running the LLM user simulator.

Writes rq4/data/airline_replay.json.
"""

import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
os.environ.setdefault("PYTHON_DOTENV_DISABLED", "1")
os.environ.setdefault("LOGURU_LEVEL", "ERROR")

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("TAU2_DATA_DIR", str(ROOT / "vendor/tau2-bench/data"))

from tau2.agent.llm_agent import AGENT_INSTRUCTION, SYSTEM_PROMPT  # noqa: E402
from tau2.data_model.message import ToolCall  # noqa: E402
from tau2.domains.airline import environment as airline  # noqa: E402

OUT = ROOT / "rq4/data/airline_replay.json"


def split_policy(policy: str) -> dict:
    """Split policy.md into {"_intro": ..., "<## heading>": text}."""
    sections, current, buf = {}, "_intro", []
    for line in policy.splitlines():
        m = re.match(r"^##\s+(?!#)(.+)$", line)
        if m:
            sections[current] = "\n".join(buf).strip()
            current, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    sections[current] = "\n".join(buf).strip()
    return sections


def main() -> None:
    env = airline.get_environment()
    policy = env.get_policy()
    tools = [t.openai_schema for t in env.get_tools()]
    names = [t["function"]["name"] for t in tools]
    tool_types = {n: str(env.tools.tool_type(n)).split(".")[-1] for n in names}

    tasks_out = []
    for task in airline.get_tasks("base"):
        actions = task.evaluation_criteria.actions or []
        if not actions:
            continue
        env = airline.get_environment()  # fresh DB per task
        if task.initial_state is not None:
            s = task.initial_state
            env.set_state(s.initialization_data, s.initialization_actions, s.message_history or [])
        replayed = []
        for i, a in enumerate(actions):
            msg = env.get_response(
                ToolCall(id=f"call_{task.id}_{i}", name=a.name, arguments=a.arguments)
            )
            replayed.append(
                {
                    "name": a.name,
                    "arguments": a.arguments,
                    "tool_type": tool_types.get(a.name, "UNKNOWN"),
                    "output": msg.content,
                    "error": bool(msg.error),
                }
            )
        ins = task.user_scenario.instructions
        tasks_out.append(
            {
                "task_id": task.id,
                "purpose": task.description.purpose if task.description else None,
                "reason_for_call": getattr(ins, "reason_for_call", None),
                "known_info": getattr(ins, "known_info", None),
                "task_instructions": getattr(ins, "task_instructions", None),
                "actions": replayed,
            }
        )

    data = {
        "domain": "airline",
        "system_prompt": SYSTEM_PROMPT.format(
            agent_instruction=AGENT_INSTRUCTION, domain_policy=policy
        ),
        "policy_sections": split_policy(policy),
        "tools": tools,
        "tool_types": tool_types,
        "tasks": tasks_out,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1))
    n_err = sum(a["error"] for t in tasks_out for a in t["actions"])
    n_pts = sum(len(t["actions"]) for t in tasks_out)
    print(
        f"Wrote {OUT}: {len(tasks_out)} tasks with actions, {n_pts} decision points, "
        f"{len(names)} tools, {n_err} replayed calls returned an error"
    )


if __name__ == "__main__":
    sys.exit(main())
