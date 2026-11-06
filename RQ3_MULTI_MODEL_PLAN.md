# RQ3 first priority: replication across model sizes

Updated November 3, 2026 (Arizona), following Venkatesh's instruction to replicate
each experiment using more than two models of different sizes.

## November 5: RQ2 handoff

Manav reports completed RQ2 runs on Qwen3-4B, 8B, 14B and 32B using the
same 142 airline decision contexts. These are RQ2 results, not completed RQ3
replications. RQ3's first target remains 4B/8B/14B; 32B can follow.

His corrected scoring definition is the complete multi-token tool name plus
the closing quote. The prompt already ends at the opening quote. Sum token
log probabilities and normalize across the 14 tool candidates. For RQ3,
use his uncached full-sequence implementation as the proposed reference:
one forward pass per candidate, BF16 model, FP32 log-softmax, SDPA, no
sampling. Preserve the existing FP32/math pilot as diagnostic evidence.

His reported 14B rescore covers 37 points and 444 conditions: mean absolute
gold-tool probability differences of 0.45 percentage points overall and
0.73 points for no trace; worst no-trace difference 8.65 points and worst across all conditions
17.38 points, with 3 of 444 top-tool changes (compare.txt). RQ2 summaries stayed within 0.005. This supports the
robustness of his RQ2 conclusions, not numerical equivalence or a guarantee
about RQ3. His gold-tool differences also use a different statistic from
our earlier maximum difference across candidates.

### Verified from Manav commit 8731f268d86a39e27b6730bab902139bf041223c

The multi-model README confirms greedy decoding and the 1536-token cap.
Exports include 26 successful 4B, 36 successful 8B and 37 successful 14B
model-native traces. Their success-ID intersection is:

    t1_a0 t32_a0 t32_a2 t41_a2 t43_a1 t44_a16 t45_a0 t48_a0 t49_a0

These nine points are a matched **greedy, all-three-success** cohort, not a
representative sample of the 142 contexts. Use one shared point first for a
smoke check, then expand to nine. Keep any sampled-trace replication separate.
The 4B and 8B revisions are not pinned in the inspected download/run scripts
or multi-model report; obtain their historical snapshot hashes from Manav.

The opt-in RQ3 adapter is `--backend rq3.hf:create_rq2_full_backend`.
It mirrors the reference input shape (append the entire candidate including
the closing quote, then ignore the post-candidate logit), uses BF16/SDPA and
FP32 log-softmax, and requires Transformers 5.20.2 and Torch 2.14.1.
Use a separate reference environment rather than upgrading the existing
4.51.3 environment in place. Build each model's snapshots with the same
reference tokenizer stack and its exact revision. The adapter has an offline
alignment test; compare actual GPU scores with Manav's output before reuse.
The batch preparation/run driver remains pending. No RQ3 jobs were submitted.

## Proposed model set

Use at least three models. Proposed dense checkpoints from one family:

| Model | Size label | Current RQ3 evidence |
| --- | --- | --- |
| Qwen/Qwen3-4B | Small | Not run |
| Qwen/Qwen3-8B | Medium | Not run |
| Qwen/Qwen3-14B | Large | One-point execution/precision pilots only; no completed full comparison |

These original Qwen3 hybrid-thinking checkpoints are a proposed controlled
size comparison, not an agreed team-wide model list. Do not substitute
Base, Instruct-2507 or Thinking-2507 variants without explicitly changing and
reporting the design. Pin exact model/tokenizer revisions before execution.
The existing 14B source revision is 40c069824f4251a91eefaf281ebe4c544efd3e18.
The historical 4B and 8B revisions have not been confirmed.

Primary model-family source: https://qwenlm.github.io/blog/qwen3/

## Immediate order of work

1. Align the canonical scoring implementation and numerical settings with the
   team. BF16 forward + FP32 probability calculation is proposed production
   policy; exact scorer/library/attention settings still need agreement.
   The 14B FP32/math result remains a diagnostic, not evidence of team-BF16 parity.
2. Build a small, predeclared matched pilot over the same frozen airline
   conversation decision points for all three sizes.
3. Generate and freeze each model's own baseline reasoning and observed tool
   choice at those points. Preserve its exact generated trace for all paired edits.
4. Prepare prompt spans and candidate token IDs with that model's own pinned
   tokenizer. Do not merely change --model on snapshots exported for 14B.
5. Run the same original/no-trace, half/quarter beginning/end truncation and
   seeded deletion conditions with identical length-control policy and metrics.
6. Compare these pilots across all three sizes before allocating another large
   14B-only run. Then expand matched coverage and complete summaries/TokenSkip
   as available, without calling unsupported methods completed.

## What stays fixed

- Frozen conversation context, gold-replay task/point IDs, policy and tool schema.
  No new user simulator or full task trajectories are required for this route.
- Same sanitization rule: tool names/variants removed; argument mentions remain.
- Identical candidate order and full multi-token tool-name-plus-delimiter scoring.
  Clarify the team's "one forward pass" phrase before changing this definition.
- Compression ratios, rounding, deletion seeds, original/no-trace controls and
  natural/padded evaluation conditions; paired comparisons within each model.
- Approved numerical/software policy, probability metric definitions and
  task-balanced reporting. Verify each new backend before treating results as
  numerically comparable.
- Generation settings and token budget once the team agrees. Current proposal:
  temperature .6, top_p .95, top_k 20, min_p 0, 1536 new tokens and fixed
  point-level seeds. This proposal does not relabel existing greedy RQ2 traces.
- Context-limit checks for every model; record overlength/truncated generations,
  failed tool parses, incorrect baseline calls and selected/excluded point counts.

## Cohort and interpretation

The full source contains 142 points. The existing 37 traces are selected for
14B success, not a neutral cross-size cohort. If these points are used in the
initial shared pilot, report that selection explicitly. Prefer predeclared
shared point coverage, record model-specific success/eligibility rates and report
any common-eligible subset separately rather than silently changing cohorts.

For own-reasoning replication, each model supplies its own trace. Feeding 14B
reasoning to 4B/8B is a separate cross-model trace-transfer experiment.
It must not be labeled a clean replication of own-reasoning compression.

Keep probability of the gold tool separate from reviewed acceptable-tool
probability; do not claim argument correctness or full-task reliability from
tool-name scores. Five deletion seeds are not five independent generation trials.

## Reporting and implementation status

A pinned model/config registry and a three-model run driver still need to be
implemented. Existing greedy exports can serve the initial pilot once pinned;
sampled trace generation is a separate pending step. Existing code
supports model-specific scoring/import interfaces, but no completed 4B/8B
adapter or replication result is claimed here.

Report per model: pinned revisions/settings, points/tasks and exclusions,
baseline gold-tool probability/accuracy, compressed gold-tool probability,
top-tool preservation, KL shift, retained token fraction, timing and memory.
Keep models/precisions separate in aggregation; compare their labeled summaries
rather than pooling their result rows.

No new model job was submitted while recording this plan.
