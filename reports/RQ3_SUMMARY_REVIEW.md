# RQ3 summary extension: execution and review

Evidence: user-supplied accounting, both summary CSVs, baseline-check JSONs and
the accepted summary text. Source trace IDs and all artifacts remain on Sol.
Source comparison and CPU reaggregation are complete; no additional GPU inference was required.

## Execution and mechanical coverage

| Target | Compressor | Job | Accounting | Paired contexts | Rows |
| --- | --- | --- | --- | --- | ---: |
| Qwen3-14B | Qwen3.6-27B | 3156927_0 | COMPLETED 0:0, 25m20s | 5/5 | 85 |
| Qwen3.6-27B | Qwen3-14B | 3155832_1 | COMPLETED 0:0, 44m52s | 4/5 | 68 |

Original attempt 3155832_0 failed the exact content guard before summary
generation. CPU preflight subsequently confirmed outer-whitespace trimming
only, and retry 3156927_0 completed. All nine fresh scored originals across
the two completed jobs match their saved candidate probabilities exactly
(maximum error 0.0). That verifies scoring consistency, not summary fidelity.

Qwen27 has nine mechanically accepted summaries, but t32_a0 failed its quarter
budget attempts, excluding the point from both-budget scoring. The ninth,
half-budget t32 summary was generated but not scored in that paired cohort.
Original data and excluded attempts must remain intact.

## Exploratory scores BEFORE semantic acceptance

| Target / cohort | Upper budget | Actual mean retained | Mean P(gold) | Gold accuracy | Original top preserved |
| --- | --- | ---: | ---: | ---: | ---: |
| 14B / 5 points | Full original | 100% | 82.24% | 80% | 100% |
| 14B / 5 points | Half | 36.89% | 97.53% | 100% | 80% |
| 14B / 5 points | Quarter | 21.96% | 79.96% | 80% | 100% |
| 27B / 4 points | Full original | 100% | 87.77% | 100% | 100% |
| 27B / 4 points | Half | 1.68% | 99.02% | 100% | 100% |
| 27B / 4 points | Quarter | 1.68% | 99.02% | 100% | 100% |

Budgets are upper limits, not actual compression lengths. Controls were matched
to each summary's actual target-token count. Cohorts and compressors differ by
target; do not compare the model means as paired evidence or a size effect.
These rows are diagnostic observations, not accepted faithful-summary claims.

## Review findings

### Qwen27: action-extraction output, not reasoning summaries

All eight scored summaries are a single JSON object with `name: [TOOL]` and
arguments. They are identical between the two requested budgets for each point:
t1_a0 uses 25 tokens, t41_a2 20, t43_a1 21 and t45_a0 21. This explains the
identical aggregate results at 1.68% retained length. The compressor supplied
an action representation instead of summarizing the reasoning, contrary to the
compression instruction. Record this as a failed summarization-output protocol
or separately labeled action-extraction diagnostic. Do not call it evidence
that 98% of reasoning can be faithfully removed. Argument values still encode
decision information even though literal tool names are masked.

The earlier mechanical validator accepted these outputs because they were
nonempty, within budget and introduced no literal candidate tool name. The
validator now rejects whole-response action JSON for future runs, including
a JSON code fence. This does not retroactively alter saved artifacts/scores or
constitute a new run. Prose fidelity still requires source review.

### Qwen14 t43_a1: half summary changes the final decision

The inspected original trace ends with immediate human transfer. Its 491-token
half-budget summary instead repeatedly concludes that the agent should ask the
user for the reservation ID first, with transfer conditional on failure. That
changes the original final action/commitment, violating the instruction to
preserve source errors and decisions. Its improved gold-tool score therefore
cannot be presented as a faithful compression improvement. Flag this summary
as decision-shifting. For a paired both-budget analysis, exclude t43_a1 at both
budgets and disclose this as a post-hoc semantic exclusion, retaining the raw
five-point results above as diagnostics.

The 394-token quarter summary ends in transfer, retaining the source's main
error, but adds a claim about human access to more detailed reservation
information not established by the inspected source. It is not an unqualified
fidelity pass either. Do not silently edit a summary after scoring it.

### Remaining Qwen14 cases: source comparison completed

Eight summaries on t1_a0, t32_a0, t41_a2 and t45_a0 are prose outputs. The user
supplied their full sanitized source traces, and an assistant qualitative source
comparison found the immediate next-tool rationale preserved at both budgets.
This is not independent human annotation or exhaustive semantic equivalence.

| Point | Next-decision finding at both budgets | Qualification |
| --- | --- | --- |
| t1_a0 | Retrieve user information using the supplied user ID to locate reservations | Subsequent cancellation checks are condensed; immediate lookup rationale retained |
| t32_a0 | Retrieve user information before modifying a reservation | Quarter summary drops date, nonstop preference and payment/new-ticket constraints; do not claim full-task semantic equivalence |
| t41_a2 | Skip the inspected two-passenger reservation and inspect UDMOP1 next | Both preserve the one-passenger criterion and lookup ID; wording about partial flights is less precise than the source's already-flown condition |
| t45_a0 | Inspect PEP4E0 before deciding cancellation/refund eligibility | Both retain the initial lookup and major eligibility checks; this does not independently verify every policy statement as correct |

Use these four cases only as an exploratory next-decision-preserving prose
subset, not a comprehensive faithful-summary population. Record t43_a1 as a
post-hoc semantic exclusion at both budgets, and show its failure alongside the
subset analysis. Do not merge this four-point summary table with the five-point
nominal deletion table without explicitly identifying the different cohorts.
The half and quarter summaries need not have monotonically ordered lengths:
t41_a2 uses 243 and 272 tokens respectively, both within their upper budgets.
This is not a failed token-count check, but reinforces reporting actual lengths.
CPU reaggregation of 68 saved rows is now complete and was supplied from Sol.
See [exact four-point aggregates](rq3-summary-reviewed-four.csv) and
[final report](RQ3_FINAL_RESULTS.md). Summaries preserve 4/4 top tools at both
budgets, at actual mean retention of 21.75% and 39.01%. Mean gold-tool
probabilities are 99.96% and 99.90%, respectively; full original is 99.62%.
The shorter matched end control preserves 3/4, versus 4/4 for the longer one.
Longer end retention has slightly lower KL than the summary. These are scoped
exploratory findings, with the post-hoc exclusion disclosed.

## Final-report interpretation

Keep the completed five-context deletion/truncation study as the main result.
Describe the summary extension as an attempted baseline with execution verified
but substantive fidelity/output-format failures. Report the action-only 27B
outputs and 14B decision shift as useful negative results. No new GPU run is
required to document these outcomes. Finalize prose-summary figures only for
the next-decision-reviewed subset, with scope and post-hoc exclusion disclosures.
Genuine TokenSkip remains incomplete, as agreed for the one-day scope.
