# Context-removal ablation: effect on tool-selection accuracy

**Research question.** How does removing context from an LLM's input affect its
ability to select the correct next tool?

**Two conditions (same context, one difference):**
- **A – original context:** full transcript up to and including the previous
  tool result.
- **B – previous tool result removed:** identical transcript, but the last
  `role: tool` message is removed (the preceding assistant `tool_call` is kept;
  the ASU endpoint accepts this dangling `tool_call`).

**Domain / data (reused, no full benchmark run).** tau3 release
(`tau2==1.0.1`), **airline** domain. Decision points are built from each task's
**ground-truth action sequence** (`evaluation_criteria.actions`; all are
assistant tool calls). For task `T` at step `k` (k>=1): the "context" is the
system prompt + agent greeting + a synthesized first-person user opening +
`[assistant tool_call + REAL tool result]` for actions `0..k-1` (results are
produced by executing those actions against the live `Environment`). The
**correct next tool** is `actions[k].name`. 25 airline tasks yield 99 candidate
decision points.

**Model / endpoint.** `qwen-agentworld-35b-a3b` via the ASU OpenAI-compatible
endpoint `https://openai.rc.asu.edu/v1/chat/completions` (key from
`$OPENAI_API_KEY`). `tool_choice="auto"`, `temperature=0`.
(`tool_choice="required"` hangs on this endpoint — verified.)

**Scoring.** Per decision point: `correct = (selected tool name == label)`.
`NO_TOOL` (model sent a message instead of a tool call) and wrong-tool both
count as incorrect; API errors are retried, then excluded from the denominator.

**Accurate baseline validity note.** The user opening is synthesized from the
task's `user_scenario.instructions` (reason_for_call + task_instructions +
known_info, first-person normalized). It is a faithful but approximate stand-in
for the real user-simulator dialogue.

## Files
- `run_one.py` — verify API, run ONE decision point (task 1, step 1) in both
  conditions, save to `results/decision_points.jsonl`, raw responses to
  `results/raw_logs.jsonl`.
- `run_ablation.py` — full study over all decision points; resumable
  (`--limit N`, `--fresh`). Saves incrementally to `results/decision_points.jsonl`.
- `probe_endpoint.py` — endpoint capability probe (tool calls, `tool_choice`,
  dangling tool_call tolerance).
- `analyze_tasks.py`, `analyze_traces.py`, `peek_actions.py`,
  `verify_execution.py` — data/execution validation.

## Run
```bash
# from the repo root, system Python 3.12, tau2 core deps installed
python experiments/run_one.py              # smoke test, 1 paired comparison
python experiments/run_ablation.py --limit 20 --fresh
python experiments/run_ablation.py          # all 99 decision points (resumable)
```

## Status
Setup fully validated (tau2 imports; 14 airline tool schemas load; ground-truth
actions execute and return real results; endpoint accepts dangling tool_calls).
**Blocked on data collection:** the ASU endpoint is intermittently
unresponsive — see the session log. One low-quality partial record currently
exists in `results/decision_points.jsonl` (condition A used an earlier, weaker
user message and returned `NO_TOOL`; condition B got no API response); it is
not a valid data point and should be discarded / regenerated once the endpoint
recovers (`python experiments/run_one.py`).
