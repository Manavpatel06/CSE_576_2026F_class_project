# Punarva: RQ3 meeting update

## November 14 update (supersedes earlier pending pilot status)

- Fresh own-trace pilots completed for Qwen3-14B and Qwen3.6-27B: one common
  airline context, 16 scored conditions each, with CSVs/graphs on Sol. Numeric
  summaries must still be inspected; no broad compression conclusion yet.
- Phi-4-reasoning loaded successfully but its greedy reasoning repeated and
  hit the 1536-token cap without a complete trace. No Phi compression scores.
- Separate sampled Phi diagnostic with a larger budget is prepared, not yet
  submitted. It will not be pooled with the original greedy results.
- Historical 14B BF16 reference rerun 1110526 passed on two prompts.

- Implemented half/quarter trace budgets, beginning/end truncation, five seeded
  random deletions, original/no-trace baselines and natural/padded conditions.
  Separate-model summary support exists; summaries and TokenSkip are not yet
  evaluated.
- Rebuilt 142 airline decision points and selected 37 successful saved traces
  across 23 tasks. **All four actual rebuilt input MD5s and the exact Qwen3-14B
  revision now match Manav's published originals.**
- GPU smoke job 66438744 passed on an A100 80GB: one snapshot, five conditions.
- Full control job 66440685 reached the three-hour limit and timed out.
  No completed full-run results or compression-effectiveness claim is available.
- Added cached prompt scoring and resumable per-snapshot checkpoints.
  **40 offline tests pass (rechecked November 11).** BF16 cache/full-forward GPU parity was rejected
  for no-trace (probability error 0.0175529 > 1e-4); the other three cases passed.
  The guard stopped that BF16 pilot. **FP32/math pilot 67037146 passed** all
  four comparisons at the same tolerance, then scored five conditions on one
  snapshot and produced a CSV and graph. It completed 0:0 in 12m18s.
- Next: inspect saved timing/prompt sizes and choose a full-population run
  setup; FP32 allocation pressure occurred but did not prevent pilot completion. Historical numerical parity remains unverified: Manav used Transformers
  5.20.2; our environment uses 4.51.3.

Implementation and evidence are maintained on `punarva/rq3-trace-compression`.
Keep the [README](README.md) and [job record](reports/rq3-sol-progress.json) pushed
before the meeting. Submitted work is not presented as completed results.

## November 3 priority change

Venkatesh requested replication across more than two model sizes first. Proposed
RQ3 trio: Qwen3-4B, 8B and 14B. Next is a matched small pilot with model-native
traces and a common scoring setup, then broader coverage. The 14B validation is
preliminary; 4B/8B and the completed multi-model comparison remain pending.
