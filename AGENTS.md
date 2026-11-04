# Project collaboration requirements

- Punarva owns RQ3 trace compression on `punarva/rq3-trace-compression`.
- Keep the root README current and understandable to Venkatesh: explain changes,
  purpose, validation evidence and pending work.
- Commit and push meaningful progress to the RQ3 branch, including before team
  meetings. State when a push is blocked; never describe local-only changes as
  available on GitHub.
- Record Sol job IDs, observed outcomes and model/data provenance. Submitted jobs
  remain pending until outputs are inspected. Software checks, reconstructed
  data and actual model experiments are distinct milestones.
- Keep generated datasets, caches and credentials outside tracked files. Track
  reproducible instructions and concise, accurately sourced progress records.

## Current research priority (November 3, 2026)

Venkatesh requested replication with more than two models of different sizes
as the first priority. Plan at least three sizes; proposed original Qwen3 dense
checkpoints are 4B, 8B and 14B. This selection is proposed, not yet team-approved.
Use model-native reasoning on shared frozen conversation contexts; re-scoring
14B traces with smaller models is trace transfer, a separate experiment.
Align the shared BF16 scorer/software settings and pin revisions. Preserve the
completed 14B FP32/math pilot as diagnostic evidence, not BF16 equivalence.
See RQ3_MULTI_MODEL_PLAN.md before scheduling another large 14B-only run.
