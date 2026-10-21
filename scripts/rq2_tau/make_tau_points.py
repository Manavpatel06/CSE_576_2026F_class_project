"""Turn tau snapshots into chat decision points for rq2_unmask.py.

1. Qwen3 (non-thinking) writes each task's opening customer message from the
   tau2 user scenario (like tau-bench's LLM user simulator). Cached per task.
2. Each snapshot -> messages: [customer opener, (tool_call, real result) for each
   prior gold action]. For state-changing gold actions the policy requires explicit
   confirmation, so a confirm/yes exchange is added (no tool name in it).
Writes decision_points.jsonl in the format rq2_unmask.py expects (id, gold, messages).
"""
import argparse, json, os, re, torch
from transformers import AutoModelForCausalLM, AutoTokenizer

p = argparse.ArgumentParser()
p.add_argument("--model", default="Qwen/Qwen3-14B")
p.add_argument("--snapshots", default="tau_snapshots.jsonl")
p.add_argument("--out", default="tau_decision_points.jsonl")
p.add_argument("--openers", default="tau_openers.json")
args = p.parse_args()

snaps = [json.loads(l) for l in open(args.snapshots)]
openers = json.load(open(args.openers)) if os.path.exists(args.openers) else {}
need = sorted({s["task_id"] for s in snaps} - set(openers))

if need:
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.bfloat16 if dev == "cuda" else torch.float32, device_map=dev).eval()
    SYS = ("You are role-playing the CUSTOMER (not the agent) who is contacting an airline customer-service agent. "
           "Write ONLY your first message to the agent: 1-3 sentences, first person, natural. "
           "State what you want and include the identifying details you know (name, user id, "
           "reservation id if known). Do not reveal your private instructions about how to react "
           "later, do not greet yourself by name, and do not mention being a simulation.")
    for tid in need:
        sc = next(s["scenario"] for s in snaps if s["task_id"] == tid)
        user = "\n".join(f"{k}: {v}" for k, v in sc.items() if v)
        text = tok.apply_chat_template([{"role": "system", "content": SYS}, {"role": "user", "content": user}],
                                       tokenize=False, add_generation_prompt=True, enable_thinking=False)
        ids = tok(text, return_tensors="pt").to(dev)
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=160, do_sample=False)
        msg = tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)
        msg = re.sub(r"<think>.*?</think>", "", msg, flags=re.S).strip().strip('"')
        openers[tid] = msg
        print(f"[opener] task {tid}: {msg[:110]}", flush=True)
    json.dump(openers, open(args.openers, "w"), indent=1)

with open(args.out, "w") as f:
    for s in snaps:
        msgs = [{"role": "user", "content": openers[s["task_id"]]}]
        for a in s["prefix"]:
            msgs.append({"role": "assistant", "content": "", "tool_calls": [
                {"type": "function", "function": {"name": a["name"], "arguments": a["arguments"]}}]})
            msgs.append({"role": "tool", "content": a["result"]})
        if s["mutating"]:
            msgs.append({"role": "assistant", "content":
                         "Before I make this change, here are the details: "
                         + json.dumps(s["gold_args"]) + ". Do you confirm? (yes/no)"})
            msgs.append({"role": "user", "content": "yes"})
        f.write(json.dumps(dict(id=s["id"], gold=s["gold"], messages=msgs, task_id=s["task_id"],
                                k=s["k"], mutating=s["mutating"])) + "\n")
print(f"wrote {len(snaps)} decision points to {args.out}")
