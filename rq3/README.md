# RQ3: compression on shared frozen decision points

Current status: see [the root README](../README.md) and [Sol job record](../reports/rq3-sol-progress.json). The RQ3 branch was pushed and cloned on Sol. Generated inputs have been rebuilt: 142 decision points, 81 matching saved traces and 37 successful traces. Model/tokenizer preparation job 66431579 completed with exit 0:0: 37 snapshots from 23 tasks validated, no inference. GPU smoke job 66438744 printed RQ3_GPU_SMOKE_PASSED for one snapshot and five conditions on an A100 80GB. Smoke accounting confirmed COMPLETED 0:0. Full-control job 66440685 is submitted; its outcome and numeric results have not been inspected. Manual work is paused while the submitted job can continue.

The default model is **Qwen/Qwen3-14B**, matching the team's meeting slides.
The current route uses inputs reconstructed on Sol from Manav's snapshot script, the pinned benchmark and his cached customer messages: 43 tasks with gold actions and 142 decision points. The generated files remain on Sol. All 81 saved traces matched by ID and gold tool; 37 successful traces are selected. Manav's sanitizer strips tool names/variants but preserves argument mentions. Historical byte-for-byte input parity remains unverified.

## What is ready, and what is pending

Implemented locally: beginning and end truncation, seeded random token deletion,
separate-model summarization, exact-length deletion controls, fixed-token replay,
candidate-sequence scoring, gold-tool and reviewed acceptable-tool metrics,
shared-data import contracts, a scorer plugin interface, baseline parity checks,
task-balanced reporting, and 27 offline tests.

**Pending:** saved smoke-metric inspection, historical scorer parity, full RQ3 compression results and graphs, and a compatible genuine TokenSkip implementation/checkpoint. Prem's separate export/adapter is optional for this Manav-based route.

The shared importer is an explicit interface, **not a completed adapter to
Prem's unavailable file format**. The example manifest contains placeholders and
will fail until real fields/provenance are supplied. No source schema, gold
labels, stripping procedure, checkpoint or experimental result is invented.

## Experiments and metrics

For the same original snapshot, retain 1/2 and 1/4 of the evaluated tokenizer's
trace tokens, with floor rounding and a minimum of one token:

| Method | Retained content |
| --- | --- |
| Original | Entire trace |
| No trace | Empty trace between the same fixed boundaries |
| `truncate` | Beginning of trace |
| `truncate_end` | End of trace; motivated by Manav's RQ2 result |
| `random` | Random tokens in original order, five deterministic deletion seeds |
| `summary` | A separate model's reviewed summary within the target budget |
| `tokenskip` | Genuine imported TokenSkip output; not yet available |

Summaries/imported outputs can be shorter than their budget. Additional beginning,
end and random controls match their **actual** retained token count exactly.
No over-budget summary is silently truncated and counted as a successful summary.

Natural-length replay shortens the input. Padded replay adds period-token filler
after retained content, restoring original length and suffix position. Report
them separately: filler is not semantically neutral. Random deletion intentionally
may damage text; it is a baseline, not TokenSkip. Compression does not prove
lower end-to-end latency, because summary generation also costs computation.

The prefix and suffix token IDs remain exactly as exported. Shared replay scores
the exact ordered candidate token sequences supplied by the source; it does not
guess JSON formatting or replace the tool header. All variants use the same
candidate set. No reasoning is continued and no edited tool is executed.

- `p_gold0`, `p_gold_compressed`, `delta_p_gold`: probability of the one gold-next-
  tool reference, and its change. This is a proxy, not an exhaustive acceptable
  next-action annotation. Gold arg correctness is not scored.
- `q0`, `q_compressed`, `delta_q`: summed probability over a **human-reviewed**
  acceptable-tool set. These remain null without reviewed labels.
- `kl_nats`: D_KL(original || edited), measuring distribution change, not correctness.
- `top_tool_preserved`: agreement with the original scoring condition.
- `observed_tool_agreement`: only available when the source supplies an observed
  generated tool; a gold reference is never substituted for that observation.
- `gold_tool_accuracy`: top candidate agrees with the gold reference.

These are probabilities renormalized over the stated tool-name candidate set,
under the source's exact conditioning and serialization. They are not the
unconditional probability of taking any action or supplying correct arguments.
They also differ from Ishita's reported 20-sample Monte Carlo estimate of q0;
do not pool those two estimators as if they were identical measurements.

Original source baseline log probabilities, when provided, are compared before
compression. Default tolerance is 1e-4 in normalized log probability; disagreement
fails visibly. Inspect model revision, precision, prompt and serialization before
changing a tolerance. Missing source baselines are marked `not_available`, never
reported as verified.

## Shared workflow on Sol

Use the team's existing GPU allocation/environment and source checkout. No user
simulator, provider key, new full baseline, or task DB replay is needed **once
the real shared frozen inputs are available**. Do not rerun Ishita's 200 baseline
simulations just to start RQ3. Keep initial comparisons on the same shared points.

### 1. Use the existing RQ3 branch

The branch already exists and was pushed. On Sol, use `~/cse576/rq3-project`; check `git branch --show-current` and `git status --short` before updating. Keep work on `punarva/rq3-trace-compression` and use `git pull --ff-only` when the working tree is clean. Do not recreate it from an old ZIP.

The current Manav-based route uses `python -m rq3.from_rq2`. See [the current step](../START_HERE_RQ3.md) and [reproduction notes](../reports/rq3-sol-reproduction.md). The generic adapter below is optional for other actual exports.

### 2. Prepare the scorer environment

For the supplied reference Hugging Face scorer, inside your allocated GPU session:

```bash
python3.12 -m venv .venv-rq3
source .venv-rq3/bin/activate
python -m pip install -r rq3/requirements.txt
python -m unittest discover -s tests -p 'test_rq3*.py' -v
```

Use the team's CUDA-compatible PyTorch installation as appropriate. The reference
environment pins Transformers 4.51.3; it is not a fully locked GPU environment.
Record pip freeze, hardware, precision and model revisions with each run. If
using Prem's scorer/environment, preserve its versions first and use the adapter
interface below rather than reinstalling packages over it blindly. The shared
workflow itself does not import or require the tau2 package.

### 3. Inspect the real export and map it explicitly

```bash
python -m rq3.cli inspect-shared --input /path/to/actual/shared.jsonl
```

This prints field structure/types, not conversation contents. For a JSON array,
use `--format json`; if nested, also give `--records-path snapshots` (replace with
the actual path). No format is inferred from screenshots.

Copy `rq3/shared-import.example.json` to your own manifest. Fill **actual** source
repository, branch, commit, model revision, tokenizer fingerprint, score scope,
trace preprocessing and field paths. Dotted paths and numeric array indices are
supported. The default expected candidate count is 14 for airline.

Required mapped fields: `snapshot_id`, `task_id`, `prefix_ids`, `trace_ids`,
`suffix_ids`, `candidate_tools`, `candidate_token_ids`, `gold_tool`.
Optional: `reference_tool`, `trial`, `turn`, `trace_text`, `source_baseline_logp`.

The exact candidate token sequences must be unique and prefix-free in source
candidate order. Include the source's terminator if necessary, e.g. a closing
quote/delimiter; do not invent one in the importer. Source baseline log
probabilities must be normalized and in that same order. Reconstruct these from
the real scorer if its export does not yet contain them.

The model/tokenizer fingerprint can be obtained **using the tokenizer instance
that generated the source IDs**:

```python
from rq3.hf import tokenizer_fingerprint
print(tokenizer_fingerprint(tokenizer))
```

Do not freshly tokenize a differently formatted conversation and describe that
as lossless conversion. If source IDs are not exported, add an export at the
actual source scorer's prompt-construction boundary first. Preserve its prefix,
trace, suffix, candidate IDs and gold-tool reference there.

```bash
python -m rq3.cli import-shared --input /path/to/actual/shared.jsonl \
  --manifest artifacts/shared-manifest.json --output artifacts/shared-snapshots.jsonl
python -m rq3.cli validate --snapshots artifacts/shared-snapshots.jsonl
```

Import preserves exact IDs and records source/manifest hashes. Tool-name/argument
stripping is an upstream declaration that must be reviewed against real code.
The importer does not silently strip identifiers or claim the declaration was
independently verified. It also does not turn `gold_tool` into acceptable labels.

### 4. One-snapshot smoke check, then full controls

```bash
python -m rq3.cli evaluate --snapshots artifacts/shared-snapshots.jsonl \
  --limit 1 --output artifacts/rq3-smoke.jsonl
python -m rq3.cli evaluate --snapshots artifacts/shared-snapshots.jsonl \
  --output artifacts/rq3-controls.jsonl
python -m rq3.cli report --results artifacts/rq3-controls.jsonl \
  --output artifacts/rq3-graphs
python -m pip freeze > artifacts/rq3-pip-freeze.txt
```

If a process fails, no completed-looking partial results file is published.
Use a new output name for each run. Report refuses to mix model configurations,
score definitions, preprocessing or evaluation populations. Metrics are averaged
across deletion seeds within a snapshot, then snapshots within a task, then
tasks equally. No artificial confidence intervals are produced from correlated
snapshots. Record missing/excluded points and labeled coverage.

### 5. Connect the team's fast scorer when its code is available

`evaluate --backend actual_team_adapter:create_backend` loads an explicitly
chosen trusted local module. The factory is called with `model` and `revision`.
It must return an object with:

- `score_tokens(prompt_ids, candidate_token_ids)` returning one **unnormalized
  teacher-forced log likelihood** per exact candidate sequence, in order;
- `encode(text)` and `decode(ids)` using the same target tokenizer;
- `metadata` containing `model`, `resolved_revision`, `tokenizer_fingerprint`,
  and a descriptive `scorer_id` (record source version and precision too).

An adapter from Prem's actual function signatures still needs to be written
after reading his code. This package does not pretend a module named
`actual_team_adapter` exists. Verify original distributions against his exported
baselines before claiming the two scorers are interchangeable.

### 6. Add summaries and optional reviewed acceptable-tool labels

```bash
python -m rq3.cli summarize --snapshots artifacts/shared-snapshots.jsonl \
  --output artifacts/rq3-summaries.jsonl
python -m rq3.cli label-template --snapshots artifacts/shared-snapshots.jsonl \
  --output artifacts/acceptable-tool-labels.jsonl
```

Default summarizer: Qwen3-0.6B, in a separate process from the evaluated 14B model.
It sees only the sanitized trace, never the gold tool, task labels, expected
arguments or acceptable-tool annotations. Review its fidelity, identifiers and
any newly introduced tool names; disclose failures and do not silently add a
tool-name hint. Alternative summarizers can be selected explicitly. Leave
unreviewed acceptable-tool sets null. Cases where only a user-facing question
is acceptable are outside this tool-only q analysis.

```bash
python -m rq3.cli evaluate --snapshots artifacts/shared-snapshots.jsonl \
  --external artifacts/rq3-summaries.jsonl \
  --labels artifacts/acceptable-tool-labels.jsonl \
  --output artifacts/rq3-with-summaries.jsonl
python -m rq3.cli report --results artifacts/rq3-with-summaries.jsonl \
  --output artifacts/rq3-summary-graphs
```

## TokenSkip import

TokenSkip is still pending a genuine compatible checkpoint/procedure. The public
adapters inspected target Qwen2.5 Instruct/GSM8K, not this Qwen3-14B shared setup.
Do not rename random deletion or LLMLingua pruning as a completed TokenSkip run.

External JSONL rows use `snapshot_id`, exact `snapshot_sha256` from
`rq3.core.digest(snapshot)`, `method` (`summary` or `tokenskip`), `ratio`, `text`,
and `provenance` with actual `model` and `procedure`; TokenSkip additionally
requires `checkpoint`. Record revision and commands. Its text is evaluated in
the same fixed source context and matched by target-token count.

## Existing full-task trials and optional standalone collector

RQ3's default workflow needs no new full conversations. The retained standalone
`python -m rq3.collect` is an optional separate experiment and **does** need a
chosen user simulator plus the pinned benchmark installation. It generates its
own traces with tool names present, so those runs must not be pooled with the
team's sanitized gold-replay population. Its prompt/model defaults are 14B.

The generic `stratify` command accepts completed binary rewards in the documented
`domain`, `task_id`, `trial`, `reward` JSONL shape. Defaults now match Ishita's
slide: minimum four trials, pass rate <25% mostly wrong, >75% mostly right,
otherwise mixed. Exact 25% and 75% are mixed. Use `--min-trials 5` for the older
five-trial requirement, if still required; thresholds are configurable. This is
not an adapter for Ishita's raw output format. No existing baseline was rerun.

## Scope and sources

Current team focus is RQ1–4 per Ishita's slide. RQ5 reliability and full argument
correctness are not prerequisites for this compression study. Manav's result
motivates end truncation; RQ3 must independently measure whether compression
preserves choices. No team's numbers are counted as Punarva's own results.

Team direction comes from screenshots shared on October 23, 2026. Manav's actual branch source was inspected; Sol progress is recorded from Punarva's terminal output. Prem's separate fork was not inspected. Existing upstream links:

- https://huggingface.co/Qwen/Qwen3-14B
- https://github.com/sierra-research/tau2-bench/tree/4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699
- https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/models/qwen3/modeling_qwen3.py
- https://github.com/hemingkx/TokenSkip

## October 30: original-input provenance update

Manav published original inputs at `3e821dc2417cccf44c87958a9aaf69fb2ccb13c8`. All six
published checksums verify locally. Reconstructing from his original snapshots
and cached openers matches his parsed original points. Our actual Sol rebuilt
files still need checksum comparison. The exact source model revision is
`40c069824f4251a91eefaf281ebe4c544efd3e18`; our saved revision remains unchecked.
His reported Transformers version is 5.20.2, versus our 4.51.3. Numerical scorer
agreement is not established. This supersedes earlier notes about originals or
the historical revision being unavailable. Full-job 66440685 outcome remains
uninspected. See the current root README and original-input audit report.

## Latest verified status: October 30 Sol output

All four actual rebuilt input MD5s match Manav originals, and our saved model
revision matches 40c069824f4251a91eefaf281ebe4c544efd3e18. Job 66440685
TIMEOUT at its three-hour limit; no completed full-run report is confirmed.
A cached scorer and resumable per-snapshot runner are implemented; 36 offline
tests pass. A new GPU cache/full-forward equivalence pilot is pending.
Historical numerical parity remains unverified because Transformers versions
differ. This supersedes earlier pending-hash, unknown-revision and submitted-job
notes above. See the root README for current commands and evidence.

## Latest: cached pilot gate rejected (October 30)

Job 67032161 stopped at the unchanged probability gate: no-trace error
0.0175529 > 1e-4; the other three cases passed. All top tools agreed.
No complete pilot results or point checkpoints were accepted. Final scheduler
accounting has not been supplied. 39 offline tests now pass. An explicit
FP32/math-attention diagnostic is prepared, not submitted; it keeps the same
model revision and tolerance but is not historical BF16 parity. Full controls
remain blocked. This supersedes earlier pending-pilot statements. See the root
README and START_HERE_RQ3.md for current status.

## Latest verified outcome: FP32 pilot passed (October 30)

Job 67037146 COMPLETED 0:0 in 12m18s, with RQ3_FP32_PILOT_PASSED.
All four FP32/math parity checks pass (maximum probability error 1.67931e-6
below unchanged 1e-4 tolerance; top tools agree). One snapshot completed five
conditions in the checkpoint runner, producing a CSV and one graph. Two
allocation warnings did not prevent successful completion. This is current-stack
FP32/math validation on the tested prompts, not historical BF16 equivalence or
a full-population result. Next inspect saved timings and the 37 prompt sizes
before choosing a full-run setup. This supersedes earlier pending-FP32 notes.
See the root README and reports/rq3-fp32-pilot-evidence.json.
