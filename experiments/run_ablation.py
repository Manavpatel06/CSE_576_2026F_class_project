"""
Experiment: How does removing the previous tool result from an LLM's input
affect its ability to select the correct next tool?

Design (minimal, reuses the existing tau2/tau3 airline setup, no full benchmark):
  - Decision points are derived from each airline task's GROUND-TRUTH action
    sequence (task.evaluation_criteria.actions). All actions are assistant tool
    calls. A decision point at step k (k>=1) is: the agent has just received the
    REAL result of ground-truth action k-1 (executed against the live airline
    Environment) and must select the next tool, whose correct name is
    action k's name.
  - Condition A (original context): full transcript = system prompt + agent
    greeting + synthesized user opening + [assistant tool_call + real tool
    result] for actions 0..k-1.
  - Condition B (previous tool result removed): identical transcript but with
    the LAST tool-result message removed (the preceding assistant tool_call is
    kept; the endpoint accepts this dangling tool_call -- verified).
  - The model (qwen-agentworld-35b-a3b via the ASU OpenAI-compatible endpoint)
    is probed once per condition with tool_choice="auto", temperature=0.
  - Tool-selection accuracy = fraction of decision points where the selected
    tool name equals the ground-truth next action name.

Reuses tau2 code for: domain loading, tool schemas (Tool.openai_schema), the
exact agent system prompt (tau2.agent.llm_agent.SYSTEM_PROMPT), and real tool
execution (Environment.get_response). No user simulator and no benchmark run.

Results are saved incrementally to experiments/results/ so a run can be resumed.
"""
import os
import sys
import json
import time
import uuid
import argparse
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "vendor" / "tau2-bench" / "src"))
os.environ.setdefault("TAU2_DATA_DIR", str(REPO / "vendor" / "tau2-bench" / "data"))

from tau2.domains.airline.environment import get_environment
from tau2.agent.llm_agent import SYSTEM_PROMPT, AGENT_INSTRUCTION
from tau2.data_model.message import ToolCall

# ---- endpoint config (matches scripts/test_qwen.py) ----
BASE_URL = "https://openai.rc.asu.edu/v1/chat/completions"
MODEL = "qwen-agentworld-35b-a3b"
API_KEY = os.environ["OPENAI_API_KEY"]
HEADERS = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}

RESULTS_DIR = REPO / "experiments" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
RAW_PATH = RESULTS_DIR / "decision_points.jsonl"


def build_tool_schemas():
    env = get_environment()
    tools = env.get_tools()
    schemas = [t.openai_schema for t in tools]
    sys_prompt = SYSTEM_PROMPT.format(domain_policy=env.policy, agent_instruction=AGENT_INSTRUCTION)
    tool_names = [t.name for t in tools]
    return schemas, sys_prompt, tool_names


def synthesize_user_opening(task):
    """Build a single natural user opening from the task's user scenario.
    Includes the reason for the call and known facts; excludes reactive
    task_instructions (those are conditional on the agent's responses)."""
    instr = (task.get("user_scenario") or {}).get("instructions") or {}
    parts = []
    rfc = instr.get("reason_for_call")
    if rfc:
        parts.append(rfc)
    ki = instr.get("known_info")
    if ki:
        parts.append("What I know: " + ki)
    return "Hi, I'm calling customer service. " + "\n\n".join(parts) if parts else "Hi, I need help."


def replay_actions(actions):
    """Execute ground-truth actions against a FRESH environment and return the
    list of (tool_call_message, tool_result_message) pairs in OpenAI format,
    using the REAL tool results."""
    env = get_environment()
    pairs = []
    for a in actions:
        cid = f"call_{uuid.uuid4().hex[:12]}"
        tc_msg = {
            "role": "assistant",
            "content": None,
            "tool_calls": [{
                "id": cid, "type": "function",
                "function": {"name": a["name"], "arguments": json.dumps(a["arguments"])},
            }],
        }
        tc = ToolCall(id=cid, name=a["name"], arguments=a["arguments"], requestor="assistant")
        res = env.get_response(tc)
        tool_msg = {"role": "tool", "tool_call_id": cid, "content": res.content}
        pairs.append((tc_msg, tool_msg))
    return pairs


def call_llm(messages, tool_schemas, timeout=120, retries=2):
    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": tool_schemas,
        "tool_choice": "auto",
        "temperature": 0,
        "max_tokens": 512,
    }
    last_err = None
    for attempt in range(retries + 1):
        try:
            r = requests.post(BASE_URL, headers=HEADERS, json=payload, timeout=timeout)
            if r.status_code != 200:
                last_err = f"HTTP {r.status_code}: {r.text[:200]}"
                if r.status_code >= 500 or r.status_code == 429:
                    time.sleep(2 * (attempt + 1))
                    continue
                return {"selected": None, "error": last_err, "raw": None}
            data = r.json()
            msg = data["choices"][0]["message"]
            tcs = msg.get("tool_calls") or []
            if tcs:
                names = [tc["function"]["name"] for tc in tcs]
                return {"selected": names[0], "n_tool_calls": len(names), "all": names,
                        "error": None, "content": msg.get("content")}
            return {"selected": "NO_TOOL", "n_tool_calls": 0, "all": [],
                    "error": None, "content": msg.get("content")}
        except requests.exceptions.Timeout:
            last_err = "timeout"
            time.sleep(3 * (attempt + 1))
        except Exception as e:
            last_err = f"exc: {e!r}"
            time.sleep(2 * (attempt + 1))
    return {"selected": None, "error": last_err, "raw": None}


def build_decision_points(tasks, max_dps=None, max_per_task=None):
    dps = []
    for t in tasks:
        actions = (t.get("evaluation_criteria") or {}).get("actions") or []
        if len(actions) < 2:
            continue
        count = 0
        for k in range(1, len(actions)):
            if max_per_task is not None and count >= max_per_task:
                break
            dps.append({
                "task_id": t["id"],
                "step": k,                       # index of the action to predict (0-based)
                "label": actions[k]["name"],     # correct next tool
                "prior_actions": actions[:k],    # actions already "taken" (their results form context)
                "label_args": actions[k].get("arguments"),
            })
            count += 1
            if max_dps is not None and len(dps) >= max_dps:
                return dps
    return dps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="max decision points")
    ap.add_argument("--max-per-task", type=int, default=None)
    ap.add_argument("--fresh", action="store_true", help="overwrite previous results")
    args = ap.parse_args()

    tool_schemas, sys_prompt, tool_names = build_tool_schemas()
    tasks = json.loads((REPO / "vendor/tau2-bench/data/tau2/domains/airline/tasks.json").read_text())
    dps = build_decision_points(tasks, max_dps=args.limit, max_per_task=args.max_per_task)
    print(f"Built {len(dps)} decision points. Tools: {tool_names}", flush=True)

    # resume support
    done_keys = set()
    if not args.fresh and RAW_PATH.exists():
        with open(RAW_PATH) as f:
            for line in f:
                try:
                    r = json.loads(line)
                    done_keys.add((r["task_id"], r["step"]))
                except Exception:
                    pass
        print(f"Resuming; {len(done_keys)} decision points already done.", flush=True)
    elif args.fresh and RAW_PATH.exists():
        RAW_PATH.unlink()

    GREETING = "Hi! How can I help you today?"

    out = open(RAW_PATH, "a", encoding="utf-8")
    n_ok = n_err = 0
    t0 = time.time()
    for idx, dp in enumerate(dps):
        key = (dp["task_id"], dp["step"])
        if key in done_keys:
            continue
        # build transcript prefix up to and including the previous tool result
        pairs = replay_actions(dp["prior_actions"])
        task = next(t for t in tasks if t["id"] == dp["task_id"])
        opening = synthesize_user_opening(task)

        base_msgs = [
            {"role": "system", "content": sys_prompt},
            {"role": "assistant", "content": GREETING},
            {"role": "user", "content": opening},
        ]
        for tc_msg, tool_msg in pairs:
            base_msgs.append(tc_msg)
            base_msgs.append(tool_msg)

        # Condition A: original (ends with the previous tool result)
        resA = call_llm(base_msgs, tool_schemas)
        # Condition B: previous tool result removed (drop the last tool msg,
        # keep the dangling assistant tool_call)
        ablated = base_msgs[:-1] if base_msgs[-1]["role"] == "tool" else list(base_msgs)
        resB = call_llm(ablated, tool_schemas)

        record = {
            "task_id": dp["task_id"],
            "step": dp["step"],
            "label": dp["label"],
            "label_args": dp["label_args"],
            "n_prior": len(dp["prior_actions"]),
            "prior_tools": [a["name"] for a in dp["prior_actions"]],
            "condition_A_original": {
                "selected": resA.get("selected"),
                "correct": resA.get("selected") == dp["label"],
                "n_tool_calls": resA.get("n_tool_calls"),
                "content": resA.get("content"),
                "error": resA.get("error"),
            },
            "condition_B_result_removed": {
                "selected": resB.get("selected"),
                "correct": resB.get("selected") == dp["label"],
                "n_tool_calls": resB.get("n_tool_calls"),
                "content": resB.get("content"),
                "error": resB.get("error"),
            },
        }
        out.write(json.dumps(record) + "\n")
        out.flush()
        done_keys.add(key)
        if resA.get("error") or resB.get("error"):
            n_err += 1
        else:
            n_ok += 1
        if (idx + 1) % 5 == 0 or idx + 1 == len(dps):
            el = time.time() - t0
            print(f"  [{idx+1}/{len(dps)}] ok={n_ok} err={n_err} elapsed={el:.0f}s "
                  f"last: task={dp['task_id']} step={dp['step']} label={dp['label']} "
                  f"A={record['condition_A_original']['selected']}({record['condition_A_original']['correct']}) "
                  f"B={record['condition_B_result_removed']['selected']}({record['condition_B_result_removed']['correct']})",
                  flush=True)
    out.close()
    print(f"\nDone. ok={n_ok} err={n_err}. Results: {RAW_PATH}", flush=True)


if __name__ == "__main__":
    main()
