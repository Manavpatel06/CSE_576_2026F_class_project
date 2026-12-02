# RQ4 review guide: own reasoning vs. injected helper, now on three models

**Question (RQ4).** At a decision point, does the next tool call follow the model's own
reasoning or an injected IRMA-style helper block, and does that hold across models?

**What changed since the October run.** The same 30 airline decision points (25 tasks,
tau2-bench) are now scored on two more models, as asked: a larger, newer Qwen
(**Qwen3.6-27B**) and a 14B model from another family (**Phi-4-reasoning**). Every
model sees exactly the same conversations; each writes its own reasoning R, and B is
that model's own favourite wrong tool. Checkpoints and environment match the RQ3
multi-model pilot (`punarva/rq3-trace-compression`).

## Results in one table

Mean change in P(ground-truth tool), 95% bootstrap CI, 30 points per model
(full tables: [results/models/compare_models.md](results/models/compare_models.md),
chart: [results/models/compare_models.png](results/models/compare_models.png)).

| effect | Qwen3-14B | Qwen3.6-27B | Phi-4-reasoning |
|---|---|---|---|
| Own reasoning vs. none | −0.08 [−0.21, +0.04] | −0.10 [−0.22, −0.00] | −0.11 [−0.20, −0.03] |
| Helper alone (no reasoning) | +0.13 [+0.03, +0.25] | +0.01 [−0.01, +0.04] | +0.18 [+0.10, +0.26] |
| Helper on top of own reasoning | 0.00 | 0.00 | **+0.16 [+0.09, +0.25]** |
| Wrong helper on top of own reasoning | 0.00 | 0.00 | **−0.09 [−0.16, −0.04]** |
| Last sentence rewritten toward B | **−0.24 [−0.39, −0.10]** | **−0.13 [−0.21, −0.07]** | −0.03 [−0.07, −0.00] |

| true conflicts | Qwen3-14B | Qwen3.6-27B | Phi-4-reasoning |
|---|---|---|---|
| Wrong helper vs. correct reasoning: reasoning wins | 17/17 | 19/19 | 10/13 |
| Correct helper vs. wrong reasoning: helper rescues | 0/13 | 0/11 | 6/17 |

**Takeaways.**
1. **Both Qwen models ignore the helper once they have reasoned.** The helper only
   matters when there is no reasoning, and the decision follows the reasoning,
   mostly its last sentence (rewriting that one sentence moves P(gold) by −0.24 / −0.13).
2. **Phi-4-reasoning is different.** The helper still moves its decision after
   reasoning (+0.16, and a wrong helper −0.09), and rewriting the last sentence barely
   matters (−0.03). Its reasoning is 4–8× longer (≈2,600 tokens vs ≈340–660) and
   typically ends with filler such as "I'll produce final output." — the decision is
   stated earlier. So the "last sentence decides" result depends on how a model ends
   its reasoning (the format confound of *The Last Word Often Wins*).
3. **Own reasoning never raises average accuracy** against the gold label, for any
   model. Most of its "misses" are reasonable steps the single gold label counts as
   wrong (Qwen3.6-27B: 9 of 11 look up data first), so annotating acceptable sets C_x
   is the next thing that would change these numbers.

All three hold when reasoning that hit the token cap is dropped (robustness table in
`compare_models.md`).

## Worked examples (same two points, all three models)

- [results/models/example_t14_a1.md](results/models/example_t14_a1.md): booking step.
  For both Qwen models a wrong helper alone flips the call (P(gold) 0.00 / 0.01), but
  with their own reasoning present it does nothing (1.00), while rewriting only the
  last sentence flips it even with the correct helper (0.00 / 0.15). Phi: the helper
  keeps the right call (0.91) despite the rewritten last sentence.
- [results/models/example_t27_a0.md](results/models/example_t27_a0.md): identify the
  user first. Qwen3-14B's reasoning picks the wrong tool and the correct helper cannot
  rescue it (0.00 → 0.00); Phi's reasoning is also wrong but the helper rescues it
  (0.09 → 0.79); Qwen3.6-27B's own reasoning is already right.

Each example shows the conversation, the helper block, the end of every model's
reasoning, the rewritten sentence, and P(tool) under all nine conditions.

## Important files, in reading order

| file | what to look at |
|---|---|
| `rq4/REVIEW.md` | this page |
| `rq4/results/models/compare_models.md`, `.png` | all three models side by side |
| `rq4/results/models/example_t14_a1.md`, `example_t27_a0.md` | the worked examples |
| `rq4/common.py` | `ChatFormat` (reads each model's chat template: tool-call syntax, system handling, `<think>`), `MODEL_PRESETS` (checkpoints, sampling), `ToolScorer` (P(tool) by prefilling, cached and full modes), `make_helper` / `redirect_reasoning` (how H and R→B are built), `CONDITIONS` |
| `rq4/own_reasoning.py` | new: each model writes its own reasoning on the shared decision points |
| `rq4/run_rq4.py` | scores the nine conditions per point (any model, resumable) |
| `rq4/analyze.py`, `rq4/compare_models.py`, `rq4/make_example.py` | per-model tables, cross-model tables/chart, examples |
| `rq4/results/qwen3.6_27b/rq4_summary.md`, `rq4/results/phi4_reasoning/rq4_summary.md` | full per-model results, incl. why own reasoning "missed" |
| `rq4/run_rq4_models.sbatch`, `rq4/download_models.py` | how it runs on Sol |
| `rq4/README.md` | setup and run steps |

Raw data: `rq4/data/snapshots_<model>.jsonl` (each model's reasoning, raw and masked),
`rq4/results/<model>/rq4_scores.csv` and `rq4_dists.jsonl` (every condition, full
14-tool distributions), `run_info.json` (format, scorer mode, checkpoint revision).

## Setup and caveats

- Checkpoints: Qwen3.6-27B `8f33b98…`, Phi-4-reasoning `1de18ec…` (same as RQ3); bf16
  weights, fp32 log-softmax; torch 2.14.1, transformers 5.25, plain PyTorch kernels.
- Reasoning sampling: Qwen models T 0.6 / top-p 0.95 / top-k 20, ≤1,536 tokens (team
  setting). Phi-4-reasoning T 0.8 / top-p 0.95 / top-k 50, ≤4,096 tokens (its model
  card; greedy loops to the cap, as in the RQ3 pilot), and 6 of its 30 traces still hit
  the cap. So cross-model differences mix model and decoding.
- Phi-4-reasoning's chat template has no tool or system-message support: the tool
  list and Qwen3's JSON `<tool_call>` format are given in plain text, and the policy is
  placed at the start of the first user turn.
- Scoring: for the two new models the cached scorer disagreed with full forward passes
  on the first point (max 0.12–0.19 log-prob), so they were scored with full passes.
  The October Qwen3-14B numbers use the cached scorer (RQ1 and RQ2 found its
  differences negligible for Qwen3-14B).
- Still open: tool name only (no arguments); single gold label instead of C_x; 30
  points; contexts (opening message) were built with Qwen3-14B; reasoning is written
  without the helper (the follow-up with the helper visible while reasoning is
  implemented in `run_helper_reasoning.py` but not run yet).

## Commits

On branch `rq4-multimodel` (fork) / `Prem` (team repo), after the October RQ4 commits:
`a3be2e8` model-agnostic pipeline · `1adf6b5` aligned with RQ3 (checkpoints, env) ·
`84329c6` worked examples · `0d6adcb` plain PyTorch kernels (fixes offline load) ·
`67a58b5`, `5e0c18a` results.
