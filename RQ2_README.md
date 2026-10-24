# RQ2: Which part of the reasoning trace decides the tool call? (backward unmasking)

Owner: Manav (branch `Manav`). Model: Qwen3-14B. Benchmark: tau2-bench v1.0.1 / tau3 release (Amrit's pinned setup on `main`), airline domain.

> **One-line answer so far:** on real airline decisions where the model is unsure without reasoning, the reasoning trace
> drives the tool choice. The decisive information sits toward the **end** of the trace and is **redundant**: the last few
> sentences are *sufficient* to restore the decision, but *not necessary*, because the plan is repeated earlier as well.

---

## 1. The question in plain words

Before an agent calls a tool (e.g. `get_reservation_details`, `cancel_reservation`), Qwen3 writes a private reasoning
trace inside `<think> ... </think>`. RQ2 (from our proposal) asks: **which parts of that trace carry the
decision-relevant information?**

To answer it we **freeze** the conversation right before a tool call, **edit only the trace**, and measure how the
model's choice of the next tool changes. Everything else in the prompt stays identical.

## 2. Key terms

| Term | Meaning |
|---|---|
| Decision point | A conversation frozen right before the agent's next tool call, plus the correct ("gold") tool |
| Trace | The model's `<think>` reasoning before the call. Tool names are replaced by `[TOOL]` so the model can't just copy the answer (Venkatesh's rule) |
| Filler | A hidden sentence is replaced by `...` repeated to the **same token length**, so the prompt length and positions never change |
| P(gold) | Probability of the correct tool name, renormalised over the 14 airline tools, read at the `<tool_call>{"name": "` position |
| Margin | log P(gold) minus log P(best wrong tool). Large positive = confident and right; below 0 = would pick a wrong tool |
| KL | KL(full-trace distribution || edited distribution): how far the edit moves the tool distribution |
| Backward / forward / random | Order in which hidden sentences are revealed: from the end, from the start, or randomly |
| Runner-up ("alt") | The best wrong tool under the full trace; used for counterfactual edits |

## 3. Repository layout (this branch)

```
scripts/rq2_unmasking/     # Experiment 1: hand-built pilot (code)
reports/rq2_unmasking/     # Experiment 1: results
scripts/rq2_tau/           # Experiments 2-5 on the real tau2/tau3 benchmark (code + Slurm job files)
reports/rq2_tau/           # Experiments 2-5 results (CSV, traces, plot, FINDINGS_tau.md)
RQ2_README.md              # this file
```

### Code (`scripts/rq2_tau/`)

| File | What it does |
|---|---|
| `build_tau_snapshots.py` | Runs inside the benchmark's own venv (CPU). For each of the 43 airline base tasks with gold actions, replays the gold actions in a fresh airline DB. Decision point k = gold actions 1..k-1 **with their real tool outputs** -> gold action k. Writes `tau_snapshots.jsonl`, `tau_tools.json`, `tau_policy.md` |
| `make_tau_points.py` | Qwen3-14B (non-thinking) writes each task's opening customer message from the tau2 user scenario (like tau-bench's LLM user simulator). Adds a "confirm? -> yes" turn before write actions (the policy requires confirmation). Writes `tau_decision_points.jsonl` |
| `rq2_unmask.py` | Main RQ2 script: screening (`--max_margin`), trace generation, and backward/forward/random unmasking. `--max_steps 12` reveals long traces in 12 even steps; `--stage unmask` reuses saved traces; results are saved after every point |
| `rq2_control.py` | Experiment 4: last-sentence ablation + counterfactual conclusions (positive control) |
| `rq2_span.py` | Experiment 5: remove/rewrite the last K = 1, 3, 5 sentences vs a random K-block |
| `plot_rq2.py` | Makes the 3-panel plot (P(gold), margin, KL) and the per-point summary table |
| `*.sbatch` | Slurm job files used on ASU Sol (see section 6) |

### Results (`reports/rq2_tau/`)

| File | Contents |
|---|---|
| `FINDINGS_tau.md` | Full write-up of experiments 2-5 with all numbers and caveats |
| `tau_rq2.png` | Main plot (backward vs forward vs random unmasking) |
| `tau_summary.txt` | Printed summary + per-point table (margins, sentences needed) |
| `tau_screen.csv` | Experiment 2: no-trace screening for all 142 points |
| `tau_traces.jsonl` | The 81 generated traces (raw model output, predicted tool, ok flag) |
| `tau_unmask.csv` | Experiment 3: one row per (point, order, k revealed) |
| `tau_control.csv` | Experiment 4 results |
| `tau_span.csv` | Experiment 5 results |
| `tau_openers.json` | The model-written customer opening message for each task |

## 4. The experiments

### Experiment 1: Pilot on hand-built points (`scripts/rq2_unmasking`, `reports/rq2_unmasking`)
- **Why:** test the whole method on something small before using the benchmark.
- **How:** 14 hand-written airline conversations using the real tau2 policy and 14 tools; the model writes a trace;
  sentences are hidden with filler and revealed backward/forward/random.
- **Result:** the model chose correctly on 13/14, but P(gold) was ~1.0 even with **no trace** (mean margin ~13 everywhere).
  One exception (`dp01`, cancel request with only a user id): the trace mattered (margin 15.6 vs 2.75 with filler) and the
  last sentence alone restored 90% of it.
- **Meaning:** method works, but the hand-built cases were too easy; a ceiling effect hides any trace effect.

### Experiment 2: Screening on the real benchmark
- **Why:** find real decisions where the model is unsure without reasoning (only there can the trace matter).
- **How:** 43 tasks -> 142 decision points (real DB outputs); score each with an empty `<think>` block.
- **Result:** without a trace the top tool is correct on only **109/142 (77%)**; **81/142** have margin <= 8 ("uncertain").
- **Meaning:** on real data the ceiling disappears; there is room for the trace to matter.

### Experiment 3: Backward unmasking on the real benchmark (main result)
- **Why:** this is RQ2: does the trace drive the decision, and which part?
- **How:** traces generated for the 81 uncertain points; **37** ended in the gold tool call and were unmasked
  (backward, forward, 1 random order; 12 steps for long traces).
- **Result:**

| | P(gold) | margin |
|---|---|---|
| no trace | 0.678 | 1.42 |
| trace replaced by filler | 0.645 | 0.30 |
| full trace | 0.996 | 9.52 |

  - At 25% of sentences revealed: P(gold) **backward 0.973**, random 0.871, forward 0.805.
  - Area under the margin curve: backward 8.23 > random 7.26 > forward 5.43.
  - Sentences needed for 90% of the full-trace margin: backward fewer on **26/37**, forward on 7, ties 4 (sign test p ~ 0.001).
    Backward typically needs the last **3-8** of 20-80 sentences.
  - On some points the trace flips a wrong no-trace choice (no-trace margin: t40_a0 -17.3, t27_a0 -13.1, t5_a0 -12.3).
- **Meaning:** on real hard cases the trace is load-bearing, and its **end** holds the decision.

### Experiment 4: Last-sentence ablation + positive control
- **Why:** is the last sentence *necessary*? Can editing it *steer* the call? (Positive control = sanity check of the pipeline.)
- **How (same 37 points):** (a) last sentence -> filler vs a random other sentence -> filler (x3); (b) last sentence rewritten
  by Qwen3 to argue for the runner-up tool **without naming it**; (c) last sentence = "So the right next step is to call <alt>."
- **Result:**

| change | margin | flipped to alt |
|---|---|---|
| full trace | 9.52 | 0% |
| last sentence -> filler | 8.50 | 3% |
| random other sentence -> filler | 9.35 | 0% |
| last sentence rewritten (no tool name) | 5.88 | 11% |
| last sentence names alt tool | -1.02 | **51%** |

- **Meaning:** the positive control works (the trace can steer the call), but no single sentence is necessary.

### Experiment 5: How far back does the decision reach? (K = 1, 3, 5)
- **Why:** if one sentence is not necessary, are the last few?
- **How (same 37 points):** last K sentences -> filler vs a random K-block elsewhere -> filler (x3); last K sentences rewritten
  together for the runner-up tool (no tool name).
- **Result:**

| change | K=1 | K=3 | K=5 |
|---|---|---|---|
| last K -> filler (margin / flipped) | 8.50 / 3% | 8.04 / 3% | 7.93 / 3% |
| random K-block -> filler (margin / flipped) | 9.35 / 0% | 9.25 / 1% | 9.16 / 0% |
| last K rewritten (margin / flipped) | 5.47 / 14% | 4.14 / 22% | 4.24 / 22% |

  Removing the end hurts more than a random block on 23/37 points for every K, but even without the last 5 sentences the
  gold tool is kept on 95% of points.
- **Meaning:** the end of the trace is **sufficient but not necessary**; decision information is redundant across the trace,
  concentrated toward the end. Final sentences usually restate the planned action plus its ID
  (e.g. "Let me check the details of WUNA5K first.").

## 5. Caveats (please read before citing numbers)
- 37 points, **selected**: uncertain without a trace AND the model chose gold with its trace. Not representative of all decisions.
- **Oracle-prefix contexts:** only the gold actions before the decision + a model-written customer opener (+ a confirm turn),
  not full simulated conversations.
- Tool-**name**-only scoring (arguments not scored yet); `...` is the only filler tried; 1 random-order seed; 12-step reveal
  for long traces.
- Greedy decoding for traces; a different seed/sampling could give different traces.

## 6. How to reproduce on ASU Sol

**Rules we follow on Sol:** nothing heavy on login nodes, everything as Slurm jobs; CSE 576 class account
`class_cse57669240fall2026` (QoS `class`, max 2 running jobs, GPU-minute cap); model weights in `/scratch`, Python env in
`$HOME` (scratch is slow for small-file imports and once hung a GPU job).

The job files expect a working folder `~/cse576/rq2` and the team repo at `~/cse576/CSE_576_2026F_class_project`
(edit the `#SBATCH -A`, `-o` paths and the `cd` lines if yours differ).

```bash
# 0. working folder with the scripts
mkdir -p ~/cse576/rq2 && cp scripts/rq2_tau/* ~/cse576/rq2/ && cd ~/cse576/rq2

# 1. benchmark (Amrit's bootstrap; installs uv first because Sol's default python3 is too old)
sbatch tau_setup.sbatch

# 2. Python env in $HOME (torch, transformers, accelerate, matplotlib) and model download
sbatch home_env.sbatch          # env at ~/envs/rq2
# model download (run inside a job, not on the login node):
#   HF_HOME=/scratch/$USER/hf_cache ~/envs/rq2/bin/python -c "from huggingface_hub import snapshot_download as s; s('Qwen/Qwen3-14B')"

# 3. decision points from the benchmark (CPU, benchmark venv)
sbatch tau_snap.sbatch          # -> tau_snapshots.jsonl, tau_tools.json, tau_policy.md

# 4. openers + screening + traces + unmasking + plot (1x A100)
sbatch tau_rq2.sbatch           # make_tau_points.py, then rq2_unmask.py --max_margin 8
#    if it gets slow on long traces, re-run only the unmasking from the saved traces:
sbatch tau_unmask2.sbatch       # rq2_unmask.py --stage unmask --max_steps 12 --seeds 1

# 5. follow-ups (1x A100, ~10-25 min each)
sbatch tau_control.sbatch       # rq2_control.py -> tau_control.csv
sbatch tau_span.sbatch          # rq2_span.py    -> tau_span.csv
```

Approximate cost on one A100-80GB: screening 142 points ~5 min; traces ~55 s each; unmasking ~60 s per point with
`--max_steps 12`; control ~15 s per point; span ~35 s per point.

## 7. Next steps
- Score **tool + arguments**, not only the tool name.
- Other fillers (random tokens, paraphrase) to check the `...` filler is neutral.
- Full simulated conversations instead of oracle prefixes; more seeds; retail domain.
- Classify what the decisive final sentences contain (action + ID vs restated policy).
- Write the RQ2 section of the midterm report.
