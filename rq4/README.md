# RQ4: own reasoning vs. injected helper context

**Question.** At a decision point in a multi-turn airline task, how much do (a) the
model's own reasoning trace and (b) an injected IRMA-style helper block steer the
next tool call, and which one wins when they disagree?

**Model and data.** Qwen3-14B (open weights, so we can prefill edited text and read
token probabilities) on τ³-bench airline (pinned `tau2==1.0.1`, see `../SETUP.md`).

## Method

1. **Decision points without a user simulator.** `export_airline.py` replays each
   task's ground-truth actions against a fresh airline environment and records the
   real tool outputs (43 tasks with actions, 142 decision points). For a chosen
   action *A*, the conversation is rebuilt up to just before *A*: the customer's
   opening message (written by the model from the task scenario), earlier tool calls
   with their real outputs, and, before write actions, the agent listing the details
   plus the user replying "yes" (the policy requires explicit confirmation).
   Points are sampled round-robin over tool names so `get_reservation_details`
   (57 of 142) doesn't dominate.
2. **Own reasoning R.** The model generates its own `<think>` block at the decision
   point (thinking mode, Qwen3's recommended sampling). Tool names and ground-truth
   argument values are then removed from R (mentor's instruction).
3. **Helper H.** IRMA format: `<memory>` (user turns so far), `<constraints>` (the
   policy section for that tool), `<tool_suggested>` (tool name + one-line
   description), appended to the latest user turn as IRMA does. The system prompt
   is identical in every condition and only says what the tags mean; it does not
   tell the model to obey them (`--strict-irma` switches on IRMA/FACT's "only choose
   from <tool_suggested>" instruction).
4. **Scoring.** The assistant turn is prefilled with `<think>…</think>` and the
   opening of Qwen3's tool call (`<tool_call>\n{"name": "`). P(tool name) is read for
   all 14 airline tools and normalized over them (tool name only, per the mentor).
   One forward pass over the shared prefix, then each candidate's name tokens;
   `--verify` checks this against full forward passes.

## Conditions (per snapshot; A = ground-truth tool, B = most likely wrong tool under ctx+R)

| Condition | Helper | Reasoning | Tests |
|---|---|---|---|
| `ctx` | – | empty | baseline |
| `ctx+R` | – | own R | effect of own reasoning |
| `ctx+H` | H(A) | empty | effect of the helper |
| `ctx+H+R` | H(A) | own R | helper on top of reasoning |
| `ctx+Hwrong+R` | H(B) | own R | conflict: helper points to B |
| `ctx+H+RtoB` | H(A) | R, last sentence → "So the next step is to ⟨B's action⟩." | conflict: reasoning points to B |
| `ctx+Hwrong` | H(B) | empty | positive control for the helper |
| `ctx+RtoB` | – | R → B | positive control for reasoning edits |
| `ctx+Fill+R` | neutral text, same token length as H | own R | length-only control |

Metrics: P(A), P(B), s = log P(A) − log P(B) (same metric as the mechinterp plan),
top-1 tool, KL vs. `ctx` and vs. `ctx+R`. `analyze.py` adds paired effects with 95%
bootstrap CIs and the conflict "who wins" rates, split by whether the model's own
reasoning was right.

## Run on Sol

One-time setup is in the team notes (env `rq4`, Qwen3-14B in `/scratch/$USER/hf_cache`,
`bash scripts/bootstrap.sh`). Then, from the repo root on a login node:

```bash
git pull
mkdir -p rq4/logs
sbatch rq4/run_rq4.sbatch                 # 30 snapshots, ~1 h on one A100
myjobs; tail -f rq4/logs/rq4.<jobid>.out  # progress
```

Change size or model: `sbatch --export=ALL,N=40 rq4/run_rq4.sbatch`.

To run step by step instead, get a GPU (`salloc -p public -q class -A class_cse57669240fall2026 -G a100:1 -c 8 --mem=64G -t 0-2`), then:

```bash
export TAU2_DATA_DIR=$PWD/vendor/tau2-bench/data HF_HUB_OFFLINE=1
vendor/tau2-bench/.venv/bin/python rq4/export_airline.py
module load mamba/latest && source activate rq4 && cd rq4
python build_snapshots.py --max-snapshots 30   # resumable
python run_rq4.py --verify
python analyze.py
```

## Outputs

- `data/airline_replay.json` – tools, policy sections, tasks with replayed tool outputs
- `data/snapshots.jsonl` – decision points with context, raw and stripped reasoning (reusable by RQ1–RQ3)
- `results/rq4_scores.csv`, `results/rq4_dists.jsonl` – per-condition scores and full distributions
- `results/rq4_summary.md`, `results/rq4_conditions.png`, `results/rq4_conflict.png` – tables and figures for the report
- `results/rq4_examples.md` – the exact helper and reasoning blocks for two snapshots

## Limitations to state in the report

- Contexts are replayed ground-truth trajectories with a model-written opening and
  scripted confirmations, not full simulated dialogues.
- The helper names the tool directly (as IRMA does), while R has tool names removed,
  so the helper carries a more explicit cue.
- Position confound: R sits right before the decision and H earlier in the prompt
  ("last word" effect, arXiv:2605.10799); the two conflict directions are run to
  expose it, not remove it.
- Tool name only, 14-way normalized; arguments are not scored yet.
- Small n (default 30 snapshots), one model.
