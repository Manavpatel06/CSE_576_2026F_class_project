# RQ3: three-model pilot results

**Later completion inspection supersedes the Qwen3.6 interpretation below:**
its output contains multiple reasoning boundaries and quoted instructions. The
old first-marker trace extraction is ambiguous, so its compression scores require
a clean rerun before substantive interpretation. Phi produced clarification
prose rather than a tool JSON action. See [completion audit](RQ3_COMPLETION_AUDIT.md).
The table is retained as the historical diagnostic output, not validated
cross-model evidence.

The subsequent native-template probe also shows Phi drops the supplied system
message containing our policy/output instructions. Its old score distribution
must not be interpreted as performance under the intended shared policy. The
`user-v2` protocol repairs content placement; it requires a new pilot.

Evidence inspected November 14, 2026 (Arizona): Punarva's pasted Sol scheduler
logs and three summary CSVs. One airline decision point, `t1_a0`, per model.
These are new native traces with the shared task-payload protocol; historical
RQ2/FP32 scores are not pooled. Each successful run scored 16 conditions,
summarized below as eight rows after averaging five deletion seeds per ratio.

| Condition | Qwen3-14B P(gold) | Qwen3.6-27B P(gold) | Phi-4-reasoning P(gold) |
| --- | ---: | ---: | ---: |
| Full trace | 99.985% | 97.850% | 2.498% |
| No trace | 99.476% | 99.969% | 0.279% |
| First half | 99.997% | 94.618% | 6.218% |
| Last half | 99.993% | 96.018% | 1.656% |
| Random half, mean of 5 | 97.067% | 99.212% | 4.548% |
| First quarter | 99.126% | 98.588% | 7.839% |
| Last quarter | 99.139% | 94.734% | 3.603% |
| Random quarter, mean of 5 | 75.895% | 95.026% | 5.806% |

All models were scored in BF16 with FP32 log-softmax, uncached full-sequence
candidate scoring. P(gold) is normalized over the 14 tool-name-plus-closing-quote
candidates. It is not the probability of correct tool arguments or task success.
There are no reviewed acceptable-tool labels; q fields remain empty.

![Pilot probabilities and decision preservation](rq3_family_pilot.png)

Source values: [concise aggregate CSV](rq3-family-pilot-summary.csv).
Reproduce: `python scripts/plot_rq3_family_pilot.py`. All axes use the same scale.
Seed-level scores were not supplied, so no confidence intervals or seed variance
are fabricated. Five deletions are intervention replicates of one trace.

## Findings on this point

- Qwen3-14B retained its correct top-scored tool under first/end truncation at
  both budgets and every half-length random deletion. One of the five random
  quarter-length deletions changed the top tool: mean preservation 80%, mean
  P(gold) 75.895%, about 24.09 percentage points below the full-trace baseline.
  Its no-trace baseline is already high (99.476%), so this is a ceiling-limited
  point; partial random reasoning was more disruptive than removing all of it.
- Qwen3.6-27B kept the correct top-scored tool in every tested condition. Its
  probability response was not monotonic in retained trace length. Removing
  the trace increased P(gold) by about 2.12 percentage points. This does not
  establish that reasoning generally harms the model or that it outperforms 14B.
- Phi's sampled trace had an incorrect original top-scored tool. Every tested
  compressed trace preserved that wrong original tool; none made the gold tool
  top-ranked. No trace changed the top tool to another non-gold tool. This
  demonstrates why tool preservation alone cannot establish correctness.

## Different generation settings and missing action parses

Qwen traces: greedy, cap1536. Phi: the greedy cap1536 attempt failed with repeated
reasoning and no completed trace. Retry 1524478 succeeded using temperature .8,
top_p .95, top_k50, seed0 and cap4096. Both decoding and budget changed; this
does not isolate the cause or constitute a matched three-model comparison.

The observed-generated-tool agreement column was blank for Qwen3.6 and Phi.
The parser therefore did not identify a single valid generated tool name in
their final answer. Their candidate-scored results are still reported, but
must not be described as successful freely generated tool calls. Inspect the
saved completions and the original candidate top tools before expanding coverage.
Phi's poor score may reflect the adapted prompt/forced output format as well as
model behavior; these results do not establish an overall family ranking.

## Compute and next steps

| Run | Status | Wall time |
| --- | --- | --- |
| 1438007_0: Qwen3-14B | Completed 0:0 | 4m07s |
| 1438007_1: Qwen3.6-27B | Completed 0:0 | 12m02s |
| 1438007_2: Phi greedy | Failed 1:0; incomplete reasoning | 2m04s |
| 1524478: Phi sampled diagnostic | Completed 0:0 | 5m28s |

Qwen3.6 used fallback reference kernels; runtime is not a controlled efficiency
comparison. Keep all original outputs and failed generations on Sol.

Next: inspect Qwen3.6/Phi final-answer parsing and score distributions; agree a
common generation policy before fresh matched replication; expand predeclared
context coverage with exclusions and per-task reporting. Then add padded
controls, summaries and genuine TokenSkip. No safe compression ratio or general
model ranking is established by this one-point pilot.
