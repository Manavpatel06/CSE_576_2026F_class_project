# Cached-scoring parity rejection and precision diagnostic

## Observed outcome

Pilot 67032161 printed three passing comparisons, but the no-trace maximum
normalized probability difference was **0.0175529**, above the existing 0.0001
tolerance. Top-tool agreement was true in all four cases. The guard raised
ValueError before publishing any point checkpoint or combined result.
Final scheduler accounting has not yet been supplied.

The unchanged gate correctly treats numerical distributions as a requirement,
not merely top-tool agreement. The observed rejection is recorded in
[rq3-cached-parity-failure.json](rq3-cached-parity-failure.json).

## What is known and what is not

The actual rebuilt input bytes and model revision match Manav originals.
The source remains a selected 37-point, tool-name-only comparison.
An exact-arithmetic simulated causal-model test checks token alignment and
candidate cache isolation. These tests do not establish BF16 GPU equivalence.
Reduced-precision arithmetic or different attention kernels are plausible
causes, but they are **not a confirmed explanation** for this failure.

Background primary documentation:
https://docs.pytorch.org/docs/2.14/notes/numerical_accuracy.html
https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/models/qwen3/modeling_qwen3.py

## Diagnostic only

scripts/rq3_fp32_pilot.sbatch selects the opt-in create_fp32_backend factory:
same model/revision, FP32 arithmetic, highest float32 matmul precision (no TF32
speedup), math SDPA, single GPU without CPU offload. The preflight requires an
80GB GPU. FP32 uses more memory and may be slower.

The default BF16 factory is unchanged. Precision and kernel policy are recorded
in metadata, and FP32 outputs are not mixed with BF16 results.
The first check is no-trace, followed by the other three prompts.
The maximum probability tolerance remains **1e-4** and top tools must agree.
Per-tool raw scores, normalized log probabilities and timings are saved.
A failed gate stops scoring. A passing gate allows only the one-point,
five-condition diagnostic and its report, not a full-population run.

No diagnostic job has been submitted yet. Passing this diagnostic would not
establish numerical parity with Manav's historical BF16/Transformers 5.20.2
results. Decide the production numerical policy from measured diagnostics.

39 offline tests pass, including gate rejection for probability drift despite
unchanged top choice and the explicit/opt-in FP32 configuration.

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
