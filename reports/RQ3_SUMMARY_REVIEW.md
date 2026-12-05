# RQ3 summary extension: execution and review

Evidence: user-supplied accounting, both summary CSVs, baseline-check JSONs and
the accepted summary text. Source trace IDs and all artifacts remain on Sol.
No new model execution is needed to perform the remaining source comparison.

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

### Remaining Qwen14 cases

Eight summaries on t1_a0, t32_a0, t41_a2 and t45_a0 are prose outputs. Their
source fidelity is pending full comparison against the saved sanitized traces.
The half and quarter summaries need not have monotonically ordered lengths:
t41_a2 uses 243 and 272 tokens respectively, both within their upper budgets.
This is not a failed token-count check, but reinforces reporting actual lengths.
Do not mark these cases faithful before reviewing the sources. A recomputed
four-point table is provisional until that review is complete.

## Final-report interpretation

Keep the completed five-context deletion/truncation study as the main result.
Describe the summary extension as an attempted baseline with execution verified
but substantive fidelity/output-format failures. Report the action-only 27B
outputs and 14B decision shift as useful negative results. No new GPU run is
required to document these outcomes. Finalize prose-summary figures only for
cases passing source review, with post-hoc cohort/exclusion disclosures.
Genuine TokenSkip remains incomplete, as agreed for the one-day scope.
