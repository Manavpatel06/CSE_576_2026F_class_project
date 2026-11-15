# Cross-family RQ3 pilot: resumed November 13

## November 14 actual execution and Phi diagnostic

Preparation 1437203 completed 0:0 in 7m10s using Transformers 5.23.0.
Array 1438007: Qwen3-14B completed 0:0 in 4m07s; Qwen3.6-27B completed 0:0
in 12m02s. Both generated a complete trace without hitting the cap and scored
16 conditions on t1_a0, with summary CSV and graph. Qwen3.6 used correct but
slower reference kernels according to its log. Numeric rows remain uninspected.
Phi failed 1:0 in 2m04s: 1536 generated tokens, no closing reasoning delimiter,
and visibly repeated requests for a reservation ID / discussion of transfer.
This is an observed decoding failure, not a wrong-tool benchmark score.

The prepared opt-in retry preserves existing outputs and changes only Phi's
generation settings to sampling (.8/.95/top_k50, seed0) with a 4096-token cap.
It retains the experimental system prompt and pinned checkpoint. This is not
a matched greedy replication, nor a causal test isolating temperature from
budget, nor a guarantee of completion. The generator never fabricates `</think>`.
If this diagnostic works, agree and rerun a shared generation policy before
reporting a controlled three-model comparison.

After pushing and pulling the latest code, submit on Sol:

```bash
sbatch -A class_cse57669240fall2026 scripts/rq3_phi_diagnostic.sbatch \
  artifacts/rq3-family-prepared-1437203/models.json
```

No environment reinstall or model download is needed. The new output directory
is `artifacts/rq3-phi-diagnostic-JOBID`; inspect generation, coverage and logs
before claiming success. The two completed Qwen pilots must remain intact.

Pinned revisions observed in the preparation log:

| Model | Revision |
| --- | --- |
| Qwen3-14B | 40c069824f4251a91eefaf281ebe4c544efd3e18 |
| Qwen3.6-27B | 8f33b98937c6031bb49e713dee3e8e185aafd26f |
| Phi-4-reasoning | 1de18ec97600877ce63dbf60c73b998da99f0195 |

The original design and preparation instructions follow as historical context.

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
