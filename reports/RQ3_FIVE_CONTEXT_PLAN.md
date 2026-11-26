# RQ3 user-v2: five-context expansion

Status: executed as array 2367397; both Qwen models scored all five contexts,
Phi had no eligible traces. See [inspected results](RQ3_FIVE_CONTEXT_RESULTS.md).
The following records the original predeclared design, not an instruction to
resubmit the completed run. This follows the inspected corrected one-point
pilot (2364191) and successful CPU action audit. Qwen14 returns plain tool JSON;
Qwen27 returns one valid JSON code block preceded by prose. Both choose
`get_user_details`. Phi has no complete reasoning trace at the shared greedy cap.

## Frozen cohort and scope

Use the same five contexts for every model, fixed before inspecting their new
outputs. IDs were verified in the pinned source commit
`8731f268d86a39e27b6730bab902139bf041223c`.

| Point | Task | Gold tool |
| --- | --- | --- |
| t1_a0 | 1 | get_user_details |
| t32_a0 | 32 | get_user_details |
| t41_a2 | 41 | get_reservation_details |
| t43_a1 | 43 | get_reservation_details |
| t45_a0 | 45 | get_reservation_details |

This is a convenience cohort from the existing reference shortlist, not a random
sample or coverage of all 14 tools. It includes five tasks but only two gold tool
types. The old t1_a0 result is a pilot; rerun it inside this new cohort and never
count both copies as independent observations. No outcomes on the four added
contexts under user-v2 are known. This is not five independent full-task trials.

## Fixed configuration

- Models: pinned qwen14, qwen27 and phi14 from registry
  `artifacts/rq3-family-prepared-1437203/models.json`.
- Shared user-v2 policy/task placement, native chat templates and model-native
  traces; greedy, seed 0, 4096-token cap for every model and context.
- Strict reasoning-boundary audit. A single fenced JSON action may be recovered
  while format deviation is recorded; raw JSON compliance is separate.
- Same BF16 uncached tool scorer, FP32 log-softmax, natural-length first/last/
  random retention at half/quarter, five deletion seeds. Up to 80 score rows per
  model if all five traces complete.
- Never rescue selected points with different settings inside this cohort.
  Preserve cap failures, ambiguous boundaries and missing JSON actions.

One model runs at a time on A100; two hours per model is an allocation limit,
not a predicted runtime. The driver saves each generation as it finishes, then
scores the eligible cohort with per-snapshot checkpoints. A timeout during
generation may leave generation files without a completed coverage/report.
All three models' coverage and accounting must be inspected, including failed
jobs. Do not interpret scheduler completion alone as five completed points.

## Analysis

Report attempted and eligible counts per model before compression statistics.
Report per-point effects and gold-tool correctness alongside preservation. The
main cross-model comparison uses the intersection of eligible point IDs; also
show all eligible points per model separately, since completion-based selection
can bias the cohort. No invented Phi compression score for missing traces.
Distinguish recovered action identity from strict output-format compliance.
No model ranking or universal safe ratio follows from this small cohort.

## Execute on Sol after pushing and pulling

```bash
sbatch -A class_cse57669240fall2026 \
  scripts/rq3_user_v2_five_contexts.sbatch \
  artifacts/rq3-family-prepared-1437203/models.json
```

Artifacts: `artifacts/rq3-v2-five-ARRAYID/MODELKEY/`.
Logs: `rq3-v2-five-ARRAYID_INDEX.log`. Replace ARRAYID with actual submission ID.
