# RQ3 to-do: larger-model experiments

## Current deadline scope

User has one day. Follow RQ3_ONE_DAY_FINISH.md: reuse the completed five-context
Qwen14/Qwen27 snapshots, add separate-model summaries with actual-length
matched controls, review outputs and finish the report. No new model/cohort
expansion or TokenSkip integration is included in this deadline scope. The
historical proposed plan below is retained for reference; its initial pending
status is superseded by the inspected results in reports/RQ3_FIVE_CONTEXT_RESULTS.md.

Status: resumed by Punarva on November 13, 2026 (Arizona). The cross-family pilot
driver and staged Slurm scripts are prepared; no new Sol job is confirmed.
See RQ3_FAMILY_PILOT.md for the execution protocol and first CPU preparation job.

- Extend RQ3 beyond the tested Qwen3-14B model. Punarva requested a newer/larger
  Qwen (possibly Qwen3.6) plus a different model family around 14B.
- Proposed targets after checking official model cards: Qwen/Qwen3.6-27B and
  microsoft/Phi-4-reasoning (14B). Qwen3-32B remains an alternative for a
  same-generation size comparison and reuse of Manav's native traces.
- A Qwen3.6 versus Qwen3 comparison changes generation/architecture as well as
  size; report it as broader model replication, not an isolated size effect.
- Before execution, verify pinned revisions, GPU/software compatibility, native
  reasoning boundaries, tool serialization and teacher-forced scoring for each
  new model. Generate each new model's own traces; do not reuse Qwen traces as
  though they were Phi or Qwen3.6 native reasoning.
- Sources: https://huggingface.co/Qwen/Qwen3.6-27B and
  https://huggingface.co/microsoft/Phi-4-reasoning . No new model has been run.
- Fetch Manav's updated references and verify the full historical revision hash
  and native 32B traces. Latest fetch from this assistant failed authentication;
  updated remote contents have not been verified here.
- Select matched decision contexts for paired comparison with 14B. Use each
  model's own reasoning and report cohort selection and exclusions.
- Check GPU allocation and memory requirements before scheduling a small BF16
  full-sequence pilot. Do not assume 32B fits the previous A100 allocation.
- Start with original/no-trace and half/quarter compression controls, then expand
  coverage only after inspecting pilot results and resource usage.
- Final checkpoint selection remains proposed until compatibility and available
  compute are reviewed when Punarva resumes this work.
- Record job outcomes and update README, results tables, plots and midterm section.

Confirmed starting point: 14B BF16 reference job 1110526 passed the no-trace and
full-trace comparisons on t1_a0. This is not a completed 32B experiment or a
population-level compression result.
