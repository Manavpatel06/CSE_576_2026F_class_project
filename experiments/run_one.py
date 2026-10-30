"""One-shot: verify API health, then run ONE decision point in BOTH conditions
(original context vs previous tool result removed) and save immediately.

Task 1 (airline): user wants to cancel their PHL->LGA reservation (Q69X3R).
Ground-truth path: get_user_details -> get_reservation_details(Q69X3R).
Decision point (step 1): predict action[1] = get_reservation_details, after the
agent has received the REAL result of get_user_details.
"""
import os, sys, json, time, uuid, requests, re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "vendor" / "tau2-bench" / "src"))
os.environ.setdefault("TAU2_DATA_DIR", str(REPO / "vendor" / "tau2-bench" / "data"))

BASE = "https://openai.rc.asu.edu/v1/chat/completions"
MODEL = "qwen-agentworld-35b-a3b"
HDRS = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}", "Content-Type": "application/json"}
RESULTS = REPO / "experiments" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)
RAWLOG = RESULTS / "raw_logs.jsonl"


def first_person(s):
    if not s:
        return ""
    s = re.sub(r'\bYou\b', 'I', s)
    s = re.sub(r'\byou\b', 'I', s)
    s = re.sub(r'\bYour\b', 'My', s)
    s = re.sub(r'\byour\b', 'my', s)
    return s.strip()


def user_opening(task):
    ins = task["user_scenario"]["instructions"]
    parts = []
    rfc = first_person(ins.get("reason_for_call"))
    if rfc:
        parts.append(rfc)
    ti = first_person(ins.get("task_instructions"))
    if ti:
        parts.append(ti)
    ki = first_person(ins.get("known_info"))
    if ki:
        parts.append(ki)
    return "Hi, this is customer service. " + " ".join(parts)


def log_raw(tag, payload, response_json_or_err):
    with open(RAWLOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"tag": tag, "n_msgs": len(payload["messages"]),
                            "response": response_json_or_err}, ensure_ascii=False) + "\n")


def ping():
    payload = {"model": MODEL, "messages": [{"role": "user", "content": "Reply with exactly: OK"}], "max_tokens": 10}
    for a in range(4):
        t = time.time()
        try:
            r = requests.post(BASE, headers=HDRS, json=payload, timeout=40)
            print(f"PING attempt={a+1} status={r.status_code} time={time.time()-t:.1f}s", flush=True)
            if r.status_code == 200:
                return True
        except Exception as e:
            print(f"PING attempt={a+1} {e!r} time={time.time()-t:.1f}s", flush=True)
        time.sleep(4 * (a + 1))
    return False


if not ping():
    print("API_NOT_RESPONDING"); sys.exit(1)

from tau2.domains.airline.environment import get_environment
from tau2.agent.llm_agent import SYSTEM_PROMPT, AGENT_INSTRUCTION
from tau2.data_model.message import ToolCall

env = get_environment()
tool_schemas = [t.openai_schema for t in env.get_tools()]
sys_prompt = SYSTEM_PROMPT.format(domain_policy=env.policy, agent_instruction=AGENT_INSTRUCTION)

tasks = json.loads((REPO / "vendor/tau2-bench/data/tau2/domains/airline/tasks.json").read_text())
task = next(t for t in tasks if t["id"] == "1")
actions = task["evaluation_criteria"]["actions"]
prior, label = actions[:1], actions[1]["name"]

cid = f"call_{uuid.uuid4().hex[:12]}"
tc_msg = {"role": "assistant", "content": None, "tool_calls": [
    {"id": cid, "type": "function", "function": {"name": prior[0]["name"], "arguments": json.dumps(prior[0]["arguments"])}}]}
res = env.get_response(ToolCall(id=cid, name=prior[0]["name"], arguments=prior[0]["arguments"], requestor="assistant"))
tool_msg = {"role": "tool", "tool_call_id": cid, "content": res.content}
opening = user_opening(task)
print("OPENING:", opening, flush=True)

base = [
    {"role": "system", "content": sys_prompt},
    {"role": "assistant", "content": "Hi! How can I help you today?"},
    {"role": "user", "content": opening},
    tc_msg,
    tool_msg,
]


def probe(messages, tag, timeout=45, attempts=3):
    payload = {"model": MODEL, "messages": messages, "tools": tool_schemas,
               "tool_choice": "auto", "temperature": 0, "max_tokens": 300}
    for a in range(attempts):
        t = time.time()
        try:
            r = requests.post(BASE, headers=HDRS, json=payload, timeout=timeout)
            dt = time.time() - t
            if r.status_code != 200:
                log_raw(tag, payload, {"error": f"HTTP {r.status_code}", "body": r.text[:500]})
                print(f"{tag} a{a+1}: HTTP {r.status_code} {dt:.0f}s", flush=True)
                time.sleep(4 * (a + 1)); continue
            data = r.json()
            log_raw(tag, payload, data)
            ch = data["choices"][0]
            m = ch["message"]
            tcs = m.get("tool_calls") or []
            sel = tcs[0]["function"]["name"] if tcs else "NO_TOOL"
            print(f"{tag}: selected={sel} correct={sel==label} finish={ch.get('finish_reason')} "
                  f"time={dt:.1f}s content={(m.get('content') or '')[:120]!r} (a{a+1})", flush=True)
            return {"selected": sel, "correct": sel == label, "n_tool_calls": len(tcs),
                    "finish_reason": ch.get("finish_reason"), "content": m.get("content"), "time_s": round(dt, 1)}
        except Exception as e:
            log_raw(tag, payload, {"error": repr(e)})
            print(f"{tag} a{a+1}: {e!r} {time.time()-t:.0f}s", flush=True)
            time.sleep(4 * (a + 1))
    return {"selected": None, "correct": False, "error": "no_response"}


out = RESULTS / "decision_points.jsonl"

def save(rec):
    with open(out, "w", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"SAVED -> {out}", flush=True)


condA = probe(base, "COND_A_original")
save({"task_id": "1", "step": 1, "label": label, "prior_tools": [prior[0]["name"]], "n_prior": 1,
      "user_opening": opening, "condition_A_original": condA, "condition_B_result_removed": None, "model": MODEL})
condB = probe(base[:-1], "COND_B_result_removed")
save({"task_id": "1", "step": 1, "label": label, "prior_tools": [prior[0]["name"]], "n_prior": 1,
      "user_opening": opening, "condition_A_original": condA, "condition_B_result_removed": condB, "model": MODEL})
print("SUMMARY: A=%s(%s) B=%s(%s) label=%s" % (
    condA.get("selected"), condA.get("correct"), condB.get("selected"), condB.get("correct"), label), flush=True)
