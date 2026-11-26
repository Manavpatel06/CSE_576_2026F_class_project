# RQ3 five-context per-point tool switches

Evidence: Punarva's supplied read-only extraction of original/no-trace/first/end
top-scored tools from array 2367397. All 60 deterministic rows were inspected:
five points times six conditions times two models. Seed-level random-deletion
rows and per-point probabilities were not included in this extraction.

## Qwen3-14B: gold matches by point

Each check means the scored top tool matches the benchmark gold tool, not that
arguments or the complete task were evaluated.

| Point | Gold | Full | None | First half | End half | First quarter | End quarter |
| --- | --- | --- | --- | --- | --- | --- | --- |
| t1_a0 | get_user_details | Yes | Yes | Yes | Yes | Yes | Yes |
| t32_a0 | get_user_details | Yes | No | No | Yes | No | Yes |
| t41_a2 | get_reservation_details | Yes | No | Yes | Yes | No | Yes |
| t43_a1 | get_reservation_details | No | Yes | Yes | No | Yes | No |
| t45_a0 | get_reservation_details | Yes | No | Yes | Yes | No | Yes |

Specific switches:

- t32_a0: full/end retention select `get_user_details`; no trace and first
  quarter select `search_direct_flight`; first half selects
  `get_reservation_details`.
- t41_a2 and t45_a0: full/end retention and first half select
  `get_reservation_details`; no trace and first quarter select
  `cancel_reservation`. Policy/argument consequences are not adjudicated here.
- t43_a1: full/end retention select `transfer_to_human_agents`, which differs
  from benchmark gold `get_reservation_details`. No trace and beginning
  retention at either ratio select the gold tool. End retention preserves the
  original mismatch rather than repairing it.
- t1_a0 remains gold-matching across all six inspected conditions.

End-quarter preservation of 5/5 therefore comprises four preserved gold choices
and one preserved non-gold choice. First-quarter preservation is only 1/5, but
gold accuracy is 2/5 because it changes t43_a1 to gold while disrupting three
originally gold choices. First-half gold accuracy equals the baseline's 4/5,
yet it fixes t43_a1 and loses t32_a0. Equal aggregate accuracy hides these
different errors. No-trace gold accuracy is 2/5 with just 1/5 original-choice
preservation, for the same reason.

## Qwen3.6-27B

All five points select their respective gold tool in all six deterministic
conditions. The aggregate random-deletion summary separately reports 100%
gold-tool accuracy/preservation, but individual random rows have not yet been
inspected. The same tool-name decision can have different probabilities.

## Interpretation and next evidence

These observed switches support keeping original-tool preservation and gold
correctness as separate measures. They do not by themselves identify which
policy sentence or token caused a switch. Inspect t43_a1's original context and
trace before making a causal-content claim or adjudicating human transfer as
policy-invalid. Gold mismatches here remain benchmark-label comparisons,
not reviewed acceptable-action labels. Inspect t32_a0 and the two cancellation
switches next, including exact retained tokens and random seed results.

The small convenience cohort covers five tasks and two gold tool types.
This remains preliminary error analysis, not full-task reliability or a
general compression guarantee.
