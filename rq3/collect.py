"""Optional standalone collector; primary RQ3 workflow reuses shared gold-replay snapshots."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from .core import SCHEMA, TOOL_PREFIX, digest, parse_action, split_thinking, validate_snapshot


def to_chat(message):
    """Convert only model-visible tau2 message fields, without private task labels."""
    role = str(message.role)
    row = {"role": role, "content": message.content or ""}
    calls = getattr(message, "tool_calls", None)
    if calls:
        row["tool_calls"] = [{"type":"function", "id":c.id,
                              "function":{"name":c.name, "arguments":c.arguments}} for c in calls]
    if role == "tool":
        row["tool_call_id"] = message.id
    return row


def agent_class():
    from tau2.agent.base_agent import HalfDuplexAgent
    from tau2.data_model.message import AssistantMessage, MultiToolMessage, ToolCall

    class SnapshotAgent(HalfDuplexAgent):
        def __init__(self, tools, domain_policy, backend, sink, metadata, seed, max_new_tokens):
            super().__init__(tools=tools, domain_policy=domain_policy)
            self.backend, self.sink, self.metadata = backend, sink, metadata
            self.seed, self.max_new_tokens, self.turn = seed, max_new_tokens, 0
            self.schemas = [t.openai_schema for t in tools]

        def get_init_state(self, message_history=None):
            system = {"role":"system", "content":
                "You are a customer service agent. Follow the policy below. In each turn either send a message to the user or make exactly one tool call. Never mix both.\n\n<policy>\n" + self.domain_policy + "\n</policy>"}
            return [system] + [to_chat(m) for m in message_history or []]

        def generate_next_message(self, message, state):
            if isinstance(message, MultiToolMessage):
                state.extend(to_chat(m) for m in message.tool_messages)
            else:
                state.append(to_chat(message))
            self.turn += 1
            tok = self.backend.tokenizer
            prompt = tok.apply_chat_template(state, tools=self.schemas, tokenize=True,
                                             add_generation_prompt=True, enable_thinking=True)
            generated = self.backend.generate(prompt, seed=self.seed + self.turn, max_new_tokens=self.max_new_tokens)
            prefix, trace, body = split_thinking(prompt, generated, tok)
            action = parse_action(body)
            if "name" in action:
                if action["name"] not in {t.name for t in self.tools}:
                    raise ValueError(f"Generated unknown tool: {action['name']}")
                snapshot = {
                    "schema":SCHEMA, **self.metadata, **self.backend.metadata,
                    "snapshot_id":f"{self.metadata['domain']}:{self.metadata['task_id']}:{self.metadata['trial']}:{self.turn}",
                    "turn":self.turn, "prefix_ids":prefix, "trace_ids":trace,
                    "suffix_ids":self.backend.encode("</think>" + TOOL_PREFIX),
                    "trace_text":self.backend.decode(trace), "messages":state.copy(),
                    "tool_schemas":self.schemas, "candidate_tools":sorted(t.name for t in self.tools),
                    "reference_tool":action["name"], "reference_arguments":action["arguments"],
                    "original_generated_ids":generated, "data_kind":"benchmark",
                    "snapshot_scope":"model-visible context only; no environment resume support",
                    "probe":"forced native tool header; tool names only; no argument scoring",
                }
                validate_snapshot(snapshot)
                self.sink.write(json.dumps(snapshot, ensure_ascii=False) + "\n")
                self.sink.flush()
                call = ToolCall(id=f"rq3-{self.turn}", name=action["name"], arguments=action["arguments"])
                response = AssistantMessage(role="assistant", content=None, tool_calls=[call])
            else:
                response = AssistantMessage(role="assistant", content=action["content"])
            state.append(to_chat(response))
            return response, state

    return SnapshotAgent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain", choices=["airline", "retail"], default="airline")
    p.add_argument("--model", default="Qwen/Qwen3-14B")
    p.add_argument("--revision")
    p.add_argument("--user-model", required=True, help="Explicit team-approved LiteLLM user simulator model")
    p.add_argument("--user-api-base", help="Optional local/OpenAI-compatible simulator endpoint")
    p.add_argument("--task-ids", nargs="+")
    p.add_argument("--num-tasks", type=int, default=3)
    p.add_argument("--trials", type=int, default=5)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--max-steps", type=int, default=50)
    p.add_argument("--max-new-tokens", type=int, default=4096)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    if min(args.trials, args.num_tasks, args.max_steps, args.max_new_tokens) < 1:
        p.error("Counts and budgets must be positive")
    root = Path(__file__).resolve().parents[1]
    bench = root / "vendor/tau2-bench"
    lock = json.loads((root / "benchmark.lock.json").read_text(encoding="utf-8"))
    actual = subprocess.check_output(["git", "-C", str(bench), "rev-parse", "HEAD"], text=True).strip()
    if actual != lock["commit"]:
        raise ValueError("Benchmark revision differs from benchmark.lock.json")
    for name, expected in lock["data_sha256"].items():
        if name.startswith(f"data/tau2/domains/{args.domain}/"):
            import hashlib
            if hashlib.sha256((bench / name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Benchmark data differs from lock: {name}")
    os.environ["TAU2_DATA_DIR"] = str(bench / "data")
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    from tau2.orchestrator.orchestrator import Orchestrator
    from tau2.runner import build_environment, build_user, get_tasks, run_simulation
    from .hf import HFBackend
    out = Path(args.output)
    # A new directory per run prevents accidental overwrites or mixed experiments.
    out.mkdir(parents=True, exist_ok=False)
    backend = HFBackend(args.model, args.revision)
    tasks = get_tasks(args.domain, task_split_name="base", task_ids=args.task_ids,
                      num_tasks=None if args.task_ids else args.num_tasks)
    if not tasks:
        raise ValueError("No tasks selected")
    config = {**vars(args), "benchmark_commit":actual, "tasks":[t.id for t in tasks],
              "backend":backend.metadata, "agent":"rq3 local native-tool Qwen agent",
              "agent_generation":{"temperature":.6, "top_p":.95, "top_k":20},
              "user_generation":{"temperature":.7},
              "local_score_scope":"conditional tool-name probe; not argument correctness"}
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    Agent = agent_class()
    failed = 0
    with (out / "snapshots.jsonl").open("w", encoding="utf-8") as sink, (out / "trials.jsonl").open("w", encoding="utf-8") as trials:
        for task in tasks:
            for trial in range(args.trials):
                seed = args.seed + trial
                metadata = {"domain":args.domain, "task_id":task.id, "trial":trial,
                            "benchmark_commit":actual, "run_config_sha256":digest(config), "seed":seed}
                try:
                    env = build_environment(args.domain)
                    agent = Agent(env.get_tools(), env.get_policy(), backend, sink, metadata, seed, args.max_new_tokens)
                    user_args = {"temperature":.7}
                    if args.user_api_base:
                        user_args["api_base"] = args.user_api_base
                    user = build_user("user_simulator", env, task, llm=args.user_model, llm_args=user_args)
                    orch = Orchestrator(domain=args.domain, agent=agent, user=user, environment=env,
                                        task=task, max_steps=args.max_steps, max_errors=5, seed=seed)
                    result = run_simulation(orch)
                    reward = result.reward_info.reward if result.reward_info is not None else None
                    record = {**metadata, "reward":reward, "status":"completed"}
                    (out / f"trajectory-{digest([task.id, trial])[:16]}.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
                except Exception as exc:
                    failed += 1
                    # Failed runs are missing, never silently counted as successes/failures.
                    record = {**metadata, "reward":None, "status":"error", "error_type":type(exc).__name__, "error":str(exc)}
                trials.write(json.dumps(record) + "\n")
                trials.flush()
                print(json.dumps({"task_id":task.id, "trial":trial, "status":record["status"], "reward":record["reward"]}), flush=True)
    if failed:
        print(f"{failed} trial(s) errored; inspect trials.jsonl and retry before stratifying", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
