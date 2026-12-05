# Punarva: RQ3 meeting update

## December 4: summary extension and review

- Summary extension finished without regenerating original traces: 85 rows on
  five Qwen14 points, 68 on four Qwen27 points. Fresh/saved baseline probability
  differences are exactly zero at every scored point.
- Qwen27's scored outputs were 20-25-token action JSON objects, not reasoning
  summaries. Their identical outputs at both upper budgets explain the same
  1.68% actual retained fraction and identical scores. Report as an output-format
  failure/action-extraction diagnostic, not faithful reasoning compression.
- Qwen14's half-budget summaries reached 100% gold-tool accuracy before review,
  but t43_a1 changed the original immediate escalation to asking first and
  conditional escalation. This is not a faithful preservation improvement.
- Eight prose summaries on the other four Qwen14 contexts have passed a
  qualitative immediate-next-decision source comparison, with omissions of
  some later-task constraints. CPU reaggregation is complete: both budgets
  preserve 4/4 top tools at 21.75% and 39.01% actual mean retention. At the
  shorter length, matched end retention preserves 3/4 and beginning 1/4.
  Disclose the post-hoc exclusion; do not claim full semantic equivalence.
  Keep nominal five-context truncation/deletion results as the main finding.
  No new GPU run is needed to document these negative summary findings.

## November 26: corrected five-context results

- Exact t43_a1 sanitized quarters checked: both retain 432 tokens. The beginning
  retains the reservation-lookup route; the end repeatedly argues for human
  transfer. Their scored choices differ despite matched retained length and
  masked literal tool names. Semantic action cues remain; no single-sentence
  causal attribution is claimed.

- Trace inspection on t43_a1: 14B initially recognizes reservation lookup but
  later treats multiple lookups as infeasible and chooses human transfer.
  27B chooses a single lookup as the next step. Pinned policy allows sequential
  tool calls. This suggests a late reasoning error, with no sentence-level
  causal attribution claimed; scored traces sanitize tool-name mentions.

- Per-point analysis: 14B's baseline error is t43_a1, human transfer instead of
  gold reservation lookup. End retention preserves that mismatch; beginning
  retention fixes it but disrupts other correct points. First-half retention
  has the same 80% gold accuracy as full trace but makes an error on a different
  point. All five Qwen27 deterministic choices remain gold-matching.

- Completed the same five airline decision contexts with Qwen3-14B and
  Qwen3.6-27B, 80 scored conditions each, using model-native traces and matched
  greedy/4096 generation settings. Phi completed 0/5 traces before the cap;
  there are no Phi compression scores for this cohort.
- Fixed a cross-family prompt issue: Phi's native template replaced supplied
  system content. The corrected protocol puts shared policy/instructions in
  user content and verifies they survive rendering.
- Qwen3-14B: retaining the last quarter preserved the original top tool on all
  five points, versus one of five for the first quarter. Mean P(gold) was
  77.62% versus 41.51%. Baseline gold-tool accuracy was 80%, so preserving the
  original decision can also preserve an error.
- Qwen3.6: gold tool remained top-ranked in every scored condition. Mean
  P(gold) rose from 88.47% with the full trace to 95.09% without it.
- Small convenience cohort, five tasks but only two gold tool types. Results
  are tool-name scores, not argument accuracy or full-task success. Five random
  deletion seeds per point are intervention replicates, not extra tasks.
- Next: per-point/seed error analysis, then broader context coverage and
  summarization/TokenSkip baselines. See reports/RQ3_FIVE_CONTEXT_RESULTS.md
  and reports/rq3_v2_five.png for the current tables and chart.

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
