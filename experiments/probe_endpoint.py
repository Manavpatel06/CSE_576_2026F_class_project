"""Probe the ASU OpenAI-compatible endpoint:
  1. tool-calling with the airline tool schemas,
  2. tool_choice="required" vs "auto",
  3. whether a dangling assistant tool_call (no following tool result) is rejected.
This decides how to implement the "previous tool result removed" ablation.
"""
import os
import json
import sys
import requests

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "vendor" / "tau2-bench" / "src"))
os.environ.setdefault("TAU2_DATA_DIR", str(__import__("pathlib").Path(__file__).resolve().parents[1] / "vendor" / "tau2-bench" / "data"))

from tau2.domains.airline.environment import get_environment
from tau2.agent.llm_agent import SYSTEM_PROMPT, AGENT_INSTRUCTION

BASE = "https://openai.rc.asu.edu/v1/chat/completions"
MODEL = "qwen-agentworld-35b-a3b"
KEY = os.environ["OPENAI_API_KEY"]
HDRS = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}

env = get_environment()
tools = [t.openai_schema for t in env.get_tools()]
sys_prompt = SYSTEM_PROMPT.format(domain_policy=env.policy, agent_instruction=AGENT_INSTRUCTION)

user_msg = ("I want to modify my reservation. My user id is raj_sanchez_7340 "
            "and my reservation id is Q69X3R. I would like to change the flights.")


def call(messages, tool_choice, label):
    payload = {"model": MODEL, "messages": messages, "tools": tools,
               "tool_choice": tool_choice, "temperature": 0}
    try:
        r = requests.post(BASE, headers=HDRS, json=payload, timeout=90)
    except Exception as e:
        print(f"[{label}] EXC {e}")
        return
    if r.status_code != 200:
        print(f"[{label}] HTTP {r.status_code}: {r.text[:300]}")
        return
    m = r.json()["choices"][0]["message"]
    tcs = m.get("tool_calls") or []
    names = [tc["function"]["name"] for tc in tcs]
    print(f"[{label}] tool_calls={names} content={(m.get('content') or '')[:120]!r}")


base = [
    {"role": "system", "content": sys_prompt},
    {"role": "user", "content": user_msg},
]
# 1) plain auto
call(base, "auto", "auto")
# 2) required
call(base, "required", "required")

# 3) dangling tool_call: assistant tool_call with NO following tool result
dangle = base + [
    {"role": "assistant", "content": None,
     "tool_calls": [{"id": "call_001", "type": "function",
                     "function": {"name": "get_user_details", "arguments": json.dumps({"user_id": "raj_sanchez_7340"})}}]},
]
call(dangle, "auto", "dangling-tool_call-auto")
call(dangle, "required", "dangling-tool_call-required")

# 4) proper tool result then next decision (sanity)
proper = dangle + [
    {"role": "tool", "tool_call_id": "call_001",
     "content": json.dumps({"user_id": "raj_sanchez_7340", "reservation_numbers": ["Q69X3R"]})},
]
call(proper, "auto", "with-result-auto")
