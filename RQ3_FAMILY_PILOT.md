# Cross-family RQ3 pilot: resumed November 13

Punarva requested a larger/newer Qwen plus a different family around 14B.
Targets are Qwen3.6-27B, Phi-4-reasoning (14B), and a fresh Qwen3-14B control.
This tests broader replication; size, training, architecture and chat templates
are not isolated causal variables. No new model has been downloaded or run by
the assistant. Offline checks do not establish GPU compatibility.

## Design and limitations

- Begin on the same predeclared airline point `t1_a0` for all three models.
  Inputs are frozen at Manav commit `8731f268d86a39e27b6730bab902139bf041223c`.
  This is a convenient previously tested point, not random representative coverage.
- Generate each model's own trace under its native role/chat delimiters. Give
  all models a shared task payload containing conversation and tool schema and
  the same policy/instruction. This is a new prompt protocol, not exact RQ2 replay.
  Phi's system instruction is an experimental adaptation; it is not the vendor's
  exact recommended system prompt. No images are supplied to Qwen3.6.
- Greedy generation with a 1,536-new-token cap controls this initial comparison
  and differs from vendors' recommended sampling settings. Save all completions,
  cap flags, missing actions, and incomplete/empty reasoning exclusions.
  Do not fabricate a closing delimiter when generation runs out of budget.
  Increase a shared budget only after inspecting failure/coverage records.
- Retain completed native traces even when the generated tool is incorrect or
  unparseable. Record gold-tool probability separately from original-tool
  preservation and do not silently select only successful actions.
- Strip tool names in trace text using the existing sanitizer. Score complete
  tool names plus closing quote, BF16 model and FP32 log-softmax, one uncached
  forward per candidate. This adapter reuses tested causal token alignment, but
  requires actual GPU validation on each new architecture. It is not the rejected
  BF16 KV-cache shortcut.
- Original/no trace plus first/last/random retention at 50% and 25%; five random
  deletion seeds. Natural-length only for this pilot: 16 condition rows per
  eligible snapshot. Seeds are intervention replicates, not generation trials.
- Record memory, coverage, exact revisions and installed versions. Do not pool
  historical 14B/FP32 or historical RQ2 result rows with this new protocol.
- New checkpoints are pinned at preparation time, rather than claiming the
  historical revisions used by Manav. His newer references are useful for a
  separate replay extension; the assistant could not access them through GitHub.

## Stage 1: prepare on a CPU compute node

First push the branch from Windows, then pull it on Sol. From the Sol repository:

```bash
cd ~/cse576/rq3-project
git pull --ff-only
sbatch -A class_cse57669240fall2026 scripts/rq3_family_prepare.sbatch
```

The script creates `.venv-rq3-family`, leaving both existing environments intact.
It installs Torch 2.14.1 and a compatible Transformers 5.x, checks model classes
and templates before downloading each checkpoint, and records exact package
versions. It downloads all three checkpoints into the shared scratch HF cache;
expect substantial disk/network usage. The current 14B cache can be reused.

Inspect the returned job ID with `sacct` and its
`rq3-family-prepare-JOBID.log`. Success requires both COMPLETED 0:0 and
`RQ3_FAMILY_PREPARED`. The pinned registry is
`artifacts/rq3-family-prepared-JOBID/models.json`. Do not submit GPU work until
this file and the preparation log are inspected. Unsupported model classes,
missing source objects or template failures stop preparation, not silently
substitute a checkpoint.

## Stage 2: one-model-at-a-time GPU array

After inspecting preparation, pass the actual registry path as a script argument:

```bash
sbatch -A class_cse57669240fall2026 scripts/rq3_family_pilot.sbatch \
  artifacts/rq3-family-prepared-JOBID/models.json
```

Replace JOBID with the completed preparation job ID. This submits three array
tasks with concurrency limited to one: qwen14, qwen27, phi14. Each requests one
A100, 96G host RAM and two hours. The historical allocation used A100 80GB;
actual memory fit, kernels, tool-format behavior and runtime remain unverified
for the new checkpoints. There is no quantization or CPU offload. OOM or timeout
is a failure to inspect before changing allocation or experimental settings.

Logs are `rq3-family-ARRAYID_INDEX.log`. Per-model artifacts are in
`artifacts/rq3-family-ARRAYID/MODELKEY/`: configuration, generation JSON, coverage,
token snapshots, checkpointed results, CSV/plots and peak GPU memory. A pass
marker means eligible rows finished; inspect coverage before claiming all points
completed. Unfinished generations remain visible even if no point is eligible.

## Next milestone

Inspect all three logs and per-model coverage/results. Only then expand matched
context coverage, add padded controls, and proceed to summaries/TokenSkip. No
population-level conclusion follows from this one-point execution pilot.

Sources checked for architecture and model-native interfaces:
https://huggingface.co/Qwen/Qwen3.6-27B and
https://huggingface.co/microsoft/Phi-4-reasoning .
