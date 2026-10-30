# Punarva: RQ3 meeting update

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
  **36 offline tests pass.** GPU cache/full-forward equivalence and performance
  are pending a new one-point pilot.
- Next: inspect that pilot, then run/resume full deletion controls and review
  graphs. Historical numerical parity remains unverified: Manav used Transformers
  5.20.2; our environment uses 4.51.3.

Implementation and evidence are maintained on `punarva/rq3-trace-compression`.
Keep the [README](README.md) and [job record](reports/rq3-sol-progress.json) pushed
before the meeting. Submitted work is not presented as completed results.
