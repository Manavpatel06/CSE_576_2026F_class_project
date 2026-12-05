# RQ3: how much reasoning can be removed while preserving the next tool decision?

## Progress and implementation

RQ3 asks how much of an agent's reasoning trace we can remove without changing
its next tool choice. To study this, we kept the conversation, airline policy
and available tools fixed, and changed only the reasoning shown to the model.
We compared the full trace with no trace, the beginning or end of the trace,
randomly retained tokens, and summaries produced by another model.

We first reused Manav's RQ2 replay inputs to reconstruct 142 airline decision
points from 43 tasks. From these, we prepared 37 successful-trace snapshots
across 23 tasks. Preparing these inputs made the experiments possible, but it
does not mean that all 37 snapshots have been evaluated on the GPU.

Our completed main experiment uses five decision contexts, one from each of
five tasks: t1_a0, t32_a0, t41_a2, t43_a1 and t45_a0. These cover two correct
tool types. We used the airline domain of tau2-bench, pinned to commit
`4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699`, with 14 candidate tools. Each
model generated its own reasoning using greedy decoding, seed 0 and a maximum
of 4096 new tokens. The corrected user-v2 prompt keeps the policy and task
instructions in the user message so that each model receives them. Literal
tool names were masked in the traces, although descriptions of the intended
actions could still remain.

For scoring, we computed the conditional log probability of each complete tool
name, including its closing quote, and normalized the scores across the 14
tools. We used uncached full-sequence forward passes in BF16 with SDPA attention
and FP32 log-softmax. We measured the probability assigned to the correct tool,
whether the original top-ranked tool was preserved, gold-tool accuracy, KL
divergence and the proportion of trace tokens retained. Here, "gold" refers to
the benchmark's expected tool. KL divergence measures how much the tool
probability distribution changes from the full-trace baseline.

This evaluation concerns the next tool name. It does not check tool arguments
or whether the agent completes the whole task. We also do not yet have reviewed
labels for all acceptable alternative actions.

## Main five-context results

Both Qwen3-14B and Qwen3.6-27B completed all five contexts, producing 80 scored
conditions each in array 2367397. We also tried Phi-4-reasoning, but it reached
the token limit on every context without finishing its reasoning. It therefore
has no eligible compression results. We tested three models, but completed the
compression comparison on only two. Since the Qwen models differ in architecture
as well as size and generate their own traces, any difference between them cannot
be attributed to model size alone.

| Condition | 14B P(gold) | 14B preservation | 27B P(gold) | 27B preservation |
| --- | ---: | ---: | ---: | ---: |
| Full trace | 82.24% | 100% | 88.47% | 100% |
| No trace | 39.80% | 20% | 95.09% | 100% |
| Keep first half | 79.56% | 60% | 97.51% | 100% |
| Keep last half | 79.13% | 100% | 94.62% | 100% |
| Random half | 70.80% | 88% | 97.66% | 100% |
| Keep first quarter | 41.51% | 20% | 93.20% | 100% |
| Keep last quarter | 77.62% | 100% | 95.24% | 100% |
| Random quarter | 79.32% | 60% | 96.56% | 100% |

For random deletion, we used five fixed seeds at each retention level. We first
averaged these runs within each decision point, then averaged across tasks.
The five seeds give different versions of the same intervention; they do not
increase the number of independent tasks. See [the main figure](rq3_v2_five.png) and
[full results](RQ3_FIVE_CONTEXT_RESULTS.md).

For Qwen3-14B, keeping the last quarter preserved all five original tool choices,
while keeping the first quarter preserved only one. However, the original model
was correct on just four of the five contexts. On t43_a1, it chose human transfer
instead of looking up a reservation, and keeping the end of the trace preserved
that mistake too. This case shows why preserving a decision and preserving a
correct decision need to be reported separately.

We inspected the first and last quarters of that trace. Both contained exactly
432 sanitized tokens, but the beginning retained the reservation-lookup rationale
while the end repeatedly argued for escalation. The difference suggests that
which content remains matters, even at the same length. It does not establish
which individual sentence caused the choice or whether the trace faithfully
reflects the model's internal reasoning.

Qwen3.6-27B kept the correct tool first in every condition, including when the
entire trace was removed. These five contexts therefore do not establish how
much reasoning that model needs on harder tasks. Neither model's results give
us a compression ratio that we can safely apply in general.

## Exploratory summarization with actual-length controls

We then tested whether a shorter summary could preserve the decision better
than simply keeping or deleting tokens. Qwen3.6-27B summarized the 14B traces,
and Qwen3-14B summarized the 27B traces. We used greedy generation with thinking
disabled and asked for summaries within half or a quarter of the original token
count. These were upper limits: the summaries could be shorter. We did not cut
off an overlong summary to make it fit.

To make the comparison fair, we matched each beginning, end and random-deletion
control to the summary's actual token count, using the evaluated model's
tokenizer. This differs from the earlier experiment, where controls retained
approximately half or a quarter of the original trace. Jobs 3156927_0 and
3155832_1 completed 85 and 68 scored rows, respectively. The original baseline
was scored again at each included point, and all nine checks matched the saved
probabilities exactly.

Checking the summary text revealed problems that token-budget checks had missed.
For 14B's t43_a1 trace, the half-budget summary changed the final decision from
immediate escalation to asking the user first. The quarter-budget summary added
an unsupported claim. We excluded this context at both budgets after reviewing
the outputs. This was a post-hoc exclusion, and the original five-context scores
and the failed summaries remain documented.

The eight summaries for the other four contexts retained the immediate lookup
decision and its main justification in an assistant-assisted qualitative source
review. Some omitted constraints relevant to later steps, so we do not claim
that they preserve every detail or have been independently annotated by human
reviewers. All four original choices in this subset were correct, which also
limits what it can tell us about preserving incorrect decisions.

The table below was recomputed from the 68 saved rows for these four contexts.
Within each budget, every method uses the same contexts and the same retained
length for each context.

| Condition | Actual mean retained | Mean P(gold) | Gold accuracy | Top preserved | Mean KL (nats) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full original | 100% | 99.62% | 100% | 100% | 0 |
| Quarter-budget summary | 21.75% | 99.96% | 100% | 100% | 0.0146 |
| Matched beginning | 21.75% | 26.90% | 25% | 25% | 5.8587 |
| Matched end | 21.75% | 84.47% | 75% | 75% | 0.2260 |
| Matched random | 21.75% | 64.67% | 65% | 65% | 1.3675 |
| Half-budget summary | 39.01% | 99.90% | 100% | 100% | 0.0079 |
| Matched beginning | 39.01% | 51.64% | 50% | 50% | 1.9644 |
| Matched end | 39.01% | 99.19% | 100% | 100% | 0.0074 |
| Matched random | 39.01% | 83.23% | 85% | 85% | 0.4781 |

The summaries kept the correct tool first on all four contexts at both budgets.
At the shorter budget, they used an average of 21.75% of the original tokens,
a reduction of about 78.25%, while maintaining a mean gold-tool probability of
99.96%. At the same lengths, end retention preserved three of four choices and
beginning retention preserved one. The summaries' mean gold-tool probability
was 15.48 percentage points higher than the end-retention baseline.

At the longer budget, summaries and end retention both preserved all four tool
choices. End retention also had slightly lower KL divergence, so summaries were
not better on every measure. These are encouraging results for the four reviewed
contexts, but the small sample and post-hoc exclusion prevent us from treating
them as a general compression guarantee. The 99.62% full-trace baseline here
should not be compared directly with the earlier 82.24% baseline: removing
one context changed the group being evaluated. See the [chart](rq3_summary_reviewed_four.png),
[exact aggregates](rq3-summary-reviewed-four.csv) and
[review decisions](rq3-summary-review-decisions.csv).

The attempt to summarize the 27B traces did not produce usable reasoning
summaries. All eight scored outputs were short action JSON objects of 20-25
tokens. For each context, the outputs were identical at both requested budgets,
which explains their identical scores and 1.68% average retained length. We
report this as a summarization failure, rather than evidence that almost all
reasoning can be removed. Another context failed its quarter-budget checks
and was excluded from paired scoring. We updated the validator to reject
whole-response action JSON in future runs, without changing the saved results.
Since different models summarized each target's traces, a comparison between
targets would also be affected by the choice of summarizer.

## Challenges, contribution and completion status

Several implementation issues shaped the final experiment. A larger control
run reached its three-hour time limit. An attempt to speed up scoring with
cached computation produced a 1.76 percentage-point difference in candidate
probabilities in one BF16 diagnostic. A separate FP32/math-attention check
passed, but did not isolate the cause, so we retained full-sequence scoring.

Prompt and output checks also found dropped system instructions, malformed
reasoning boundaries and responses containing prose alongside JSON. We corrected
the prompt protocol and kept older pilots separate from the main results.
At the summary-validator checkpoint, 63 offline software tests passed. These
tests check the implementation; they are separate from the model experiments.
The summary failures also showed that completing a run and meeting a token
budget are not enough to establish that a summary preserves the source.

Punarva developed and ran the RQ3 compression controls and evaluation pipeline,
including input reconstruction, provenance checks, checkpointing, model
replication, numerical diagnostics, qualitative audits, plots and documentation
on ASU Sol. Manav provided the initial RQ2 replay inputs, traces and reference
scoring implementation. His separate RQ2 multi-model experiments are not part
of the RQ3 results reported here.

The completed work consists of the five-context comparison on two models,
the exploratory four-context summary comparison, and an analysis of the failed
runs and outputs. The main remaining work is to evaluate more contexts, obtain
a usable third-model comparison and independently review summary fidelity.
Length-matched filler controls, genuine TokenSkip, attribution-guided compression,
argument scoring and full-task evaluation also remain future work. These steps
would help establish whether the patterns we observed extend beyond the small
set of decisions studied here.

Code and instructions: [project repository](https://github.com/VenkyMishra/CSE_576_2026F_class_project),
branch `punarva/rq3-trace-compression`. The root README links the key reports;
raw caches and generated artifacts remain outside Git on Sol.
