# RQ3 to-do: larger-model experiments

Status: deferred by Punarva on November 13, 2026 (Arizona). Do not start model
downloads, preparation jobs, or GPU experiments until Punarva asks to resume.

- Extend RQ3 beyond the tested Qwen3-14B model; prioritize Qwen3-32B.
- Fetch Manav's updated references and verify the full historical revision hash
  and native 32B traces. Latest fetch from this assistant failed authentication;
  updated remote contents have not been verified here.
- Select matched decision contexts for paired comparison with 14B. Use each
  model's own reasoning and report cohort selection and exclusions.
- Check GPU allocation and memory requirements before scheduling a small BF16
  full-sequence pilot. Do not assume 32B fits the previous A100 allocation.
- Start with original/no-trace and half/quarter compression controls, then expand
  coverage only after inspecting pilot results and resource usage.
- Consider a still larger model or another model family after reviewing available
  compute and the team's priorities. No additional checkpoint is selected yet.
- Record job outcomes and update README, results tables, plots and midterm section.

Confirmed starting point: 14B BF16 reference job 1110526 passed the no-trace and
full-trace comparisons on t1_a0. This is not a completed 32B experiment or a
population-level compression result.
