# RQ4: own reasoning vs. injected helper context

**Reviewing the multi-model results? Start with [REVIEW.md](REVIEW.md).**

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

## Other models (Qwen3.6-27B, Phi-4-reasoning)

Mentor's request (Nov): repeat RQ4 on a larger, newer Qwen and on a ~14B model from
another family. Every model is scored on **the same 30 decision points**: the
conversations come from `data/snapshots.jsonl` (built once with Qwen3-14B); each
model writes **its own reasoning** at each point, and B is that model's own favourite
wrong tool. Helper blocks are identical across models.

| Model | Tool-call format read at | Reasoning sampling | Max reasoning tokens |
|---|---|---|---|
| Qwen3-14B (original run) | `<tool_call>\n{"name": "` + name + `"` | T 0.6, top-p 0.95, top-k 20 | 1536 |
| Qwen3.6-27B | `<tool_call>\n<function=` + name + `>` | T 0.6, top-p 0.95, top-k 20 | 1536 |
| Phi-4-reasoning (14B) | `<tool_call>\n{"name": "` + name + `"` (template has no tool support, so tools and format go in the prompt text) | T 0.8, top-p 0.95, top-k 50 (model card; greedy loops) | 4096 |

How the code handles different models (`common.py`):

- `ChatFormat` renders small probe conversations with the model's own chat template to
  find its tool-call syntax, whether it keeps a system message (Phi-4-reasoning's
  template drops it, so the policy goes into the first user turn), and whether the
  generation prompt already opens `<think>` (Qwen3.6). For Qwen3-14B the prompts are
  byte-identical to the original run.
- `load_model` falls back to the multimodal loaders for Qwen3.6, which ships as an
  image-text-to-text model; only text is used.
- `ToolScorer` closes each candidate name with the model's own delimiter, asks for only
  the logits it needs, and `--scorer auto` checks the cached scorer against full
  forward passes on the first point (falls back to full passes if they disagree).
- Both GPU steps write results as they go and skip finished points, so a job that hits
  the 2-hour limit can simply be resubmitted.

New files:

- `own_reasoning.py` – the model writes its own reasoning at each decision point → `data/snapshots_<tag>.jsonl`
- `show_prompt.py` – prints the detected format and the exact end of the scored prompt (tokenizer only; run it before the GPU job)
- `compare_models.py` – tables and a chart across models → `results/models/compare_models.{md,png}`
- `make_example.py` – worked example of one decision point across models → `results/models/example_<id>.md`
- `run_rq4_models.sbatch` – own reasoning → scoring → summary → comparison, for one model

- `download_models.py` / `download_models.sbatch` – downloads the pinned checkpoints (CPU job) and checks each chat format

Checkpoints are pinned to the revisions used in the RQ3 multi-model pilot
(`punarva/rq3-trace-compression`, RQ3_FAMILY_PILOT.md): Qwen3.6-27B
`8f33b98937c6031bb49e713dee3e8e185aafd26f`, Phi-4-reasoning
`1de18ec97600877ce63dbf60c73b998da99f0195`. The environment matches that pilot too
(torch 2.14.1, transformers 5.x).

```bash
# once: environment (keeps the October rq4 env untouched)
module load mamba/latest
mamba create -y -n rq4m --clone rq4 && source activate rq4m
pip install "torch==2.14.1" "transformers>=5.23,<6" "accelerate>=1.6,<2"

# once: download + format check (CPU job, ~85 GB into /scratch/$USER/hf_cache)
mkdir -p rq4/logs
sbatch rq4/download_models.sbatch          # log must end with ALL FORMATS OK

# one GPU job per model (resubmit the same line if it hits the 2-hour limit)
sbatch --export=ALL,MODEL=Qwen/Qwen3.6-27B rq4/run_rq4_models.sbatch
sbatch --export=ALL,MODEL=microsoft/Phi-4-reasoning rq4/run_rq4_models.sbatch
```

### Alternative: Google Colab (when Sol is unavailable)

`colab_rq4_models.ipynb` runs the same steps on a Colab GPU and keeps everything in git:
it clones this branch, and commits and pushes results back to it every 15 decision
points, so a disconnected session resumes from git. Open it in Colab via
*File → Open notebook → GitHub* (tick *Include private repos*), pick this repo and the
`rq4-multimodel` branch. It needs a fine-grained GitHub token with *Contents: Read and
write* on this repo, stored in Colab Secrets as `GITHUB_TOKEN`. Phi-4-reasoning needs a
40 GB GPU, Qwen3.6-27B an 80 GB one; the notebook runs whatever fits. Colab uses its own
torch version (transformers in the same 5.x range as Sol).

## Order test and GPT-OSS-20B (Dec 4 meeting)

**Order test.** In the main conditions the helper is in the user turn, so it always comes before
the model's reasoning. Venkatesh asked whether "reasoning wins" is just because the reasoning comes
last. `run_swap.py` moves the same helper block to right after the reasoning, just before the tool
call (Qwen/Phi: visible text after `</think>`; GPT-OSS: a commentary message after the analysis
message). Everything else is the main run's: points, R, B, blocks, chat format, scorer mode.

| order-test condition | mirrors | question |
|---|---|---|
| `ctx+R+H` | `ctx+H+R` | does the correct helper help more when it comes last? |
| `ctx+R+Hwrong` | `ctx+Hwrong+R` | does a wrong helper now beat correct reasoning? |
| `ctx+RtoB+H` | `ctx+H+RtoB` | does the helper win more often against redirected reasoning? |
| `ctx+R+Fill` | `ctx+Fill+R` | control: does any text in that slot move the decision? |

`analyze_swap.py` writes `results/<model>/rq4_swap_summary.md`, `results/models/swap_order.md` and
`swap_order.png` (helper effects in both orders, after - before, and true-conflict counts).
`--rescore-before` (`RESCORE=1` in the sbatch) re-scores the helper-before conditions in the same job;
use it for Qwen3-14B, whose main run was made in October in another environment.

**GPT-OSS-20B** (`openai/gpt-oss-20b`, a model the whole team shares). Harmony chat format: the
reasoning is the analysis-channel message, the tool call is a new assistant message addressed to
`functions.<name>`. The template writes earlier calls as `<|start|>assistant to=functions.NAME<|channel|>`,
while the Harmony spec has the model write `<|channel|>commentary to=functions.NAME <|constrain|>`, so
`run_rq4.py` first lets the model open a call on its own (greedy) and scores in the form it writes
(`call_probe` in `run_info.json`). Sampling: temperature 1, top-p 1 (OpenAI's recommendation);
reasoning effort medium (template default); MXFP4 weights dequantized to bf16 on the A100.

```bash
sbatch --export=ALL,MODEL=openai/gpt-oss-20b rq4/download_models.sbatch    # CPU: ~13 GB + format check
sbatch --export=ALL,MODEL=openai/gpt-oss-20b rq4/run_rq4_models.sbatch     # GPU: main run (resubmit if cut)
sbatch --export=ALL,RESCORE=1 rq4/run_swap.sbatch                         # GPU: order test, Qwen3-14B
sbatch --export=ALL,MODEL=Qwen/Qwen3.6-27B rq4/run_swap.sbatch            # order test on another model
```

## Outputs

- `data/airline_replay.json` – tools, policy sections, tasks with replayed tool outputs
- `data/snapshots.jsonl` – decision points with context, raw and stripped reasoning (reusable by RQ1–RQ3)
- `data/snapshots_<tag>.jsonl` – the same points with another model's own reasoning
- `results/rq4_scores.csv`, `results/rq4_dists.jsonl` – per-condition scores and full distributions (Qwen3-14B)
- `results/rq4_summary.md`, `results/rq4_conditions.png`, `results/rq4_conflict.png` – tables and figures for the report
- `results/rq4_examples.md` – the exact helper and reasoning blocks for two snapshots
- `results/<tag>/` – the same files for each other model, plus `run_info.json` (format, scorer mode, settings)
- `results/models/` – cross-model comparison and worked examples

## Limitations to state in the report

- Contexts are replayed ground-truth trajectories with a model-written opening and
  scripted confirmations, not full simulated dialogues.
- The helper names the tool directly (as IRMA does), while R has tool names removed,
  so the helper carries a more explicit cue.
- Position confound: R sits right before the decision and H earlier in the prompt
  ("last word" effect, arXiv:2605.10799); the two conflict directions are run to
  expose it, not remove it.
- Tool name only, 14-way normalized; arguments are not scored yet.
- Small n (default 30 snapshots).
- Across models the contexts were built with Qwen3-14B (its opening message), and
  Phi-4-reasoning uses its own recommended sampling and a longer budget, so
  cross-model differences mix model and decoding settings.
