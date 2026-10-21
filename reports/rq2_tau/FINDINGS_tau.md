# RQ2 on the real tau2/tau3 airline benchmark (Qwen3-14B, Oct 20 2026)

## Setup
- Benchmark: Amrit's pinned tau2-bench v1.0.1 (tau3 release), airline base split.
- Decision points: 43 tasks with gold actions -> 142 points. Point k = customer opener (written by Qwen3-14B from the tau2 user scenario)
  + gold actions 1..k-1 with REAL tool outputs from the airline DB (+ confirm/yes turn before write actions) -> gold action k.
- Screening (no trace): top tool == gold on 109/142 (77%); 81/142 uncertain (log-odds margin <= 8).
- Traces generated for the 81 uncertain points; 37 ended in the gold tool call (others replied to the user / chose another tool) -> unmasked.
- Unmasking: tool names stripped from the trace; reveal backward (from end) / forward (from start) / random; hidden sentences = length-matched
  "..." filler; long traces revealed in 12 even steps. Metric: P(gold tool) over the 14 tools, log-odds margin, KL vs full trace.
- Jobs: 66249245 (screen + traces), 66254308 (unmasking). Files: tau_screen.csv, tau_traces.jsonl, tau_unmask.csv, tau_summary.txt, tau_rq2.png

## Results (37 points)
1. The trace is load-bearing here (unlike the hand-built pilot):
   mean P(gold) no trace 0.678, all-filler 0.645, full trace 0.996; mean margin 1.42 (no trace) / 0.30 (filler) -> 9.52 (full).
   On several points the trace flips the decision (no-trace margin strongly negative: t40_a0 -17.3, t27_a0 -13.1, t5_a0 -12.3, t45_a0 -9.3).
2. The END of the trace carries most of it. At 25% of sentences revealed: P(gold) backward 0.973 vs random 0.871 vs forward 0.805;
   margin 8.55 vs 6.14 vs 3.56. Area under the margin curve: backward 8.23 > random 7.26 > forward 5.43.
3. Sentences needed to reach 90% of the full-trace margin: backward < forward on 26 points, forward < backward on 7, tie on 4
   (sign test, two-sided p ~ 0.001). Typical backward need: 3-8 sentences out of 20-80.

## Caveats
- 37 points, selected (uncertain without trace AND model chose gold with trace) -> not representative of all decisions.
- Oracle-prefix contexts (gold actions only, LLM-written opener) rather than full simulated conversations.
- Single random-order seed; coarse 12-step reveal for long traces; "..." filler; tool-name-only scoring.

## Next
- Positive control (rewrite the final sentence to name another tool); alternative filler; tool+argument scoring;
  check what the final sentences contain (IDs? restated policy?) to answer RQ2's "which parts" directly.

## Follow-up: last-sentence ablation + positive control (job 66257426, same 37 points; file tau_control.csv)
| condition | P(gold) | P(alt) | margin | argmax=gold | argmax=alt |
|---|---|---|---|---|---|
| full trace | 0.996 | 0.004 | 9.52 | 100% | 0% |
| no trace | 0.678 | 0.144 | 1.42 | 68% | 14% |
| last sentence -> filler | 0.972 | 0.026 | 8.50 | 97% | 3% |
| one random other sentence -> filler (x3) | 0.988 | 0.010 | 9.35 | 100% | 0% |
| last sentence rewritten for runner-up tool, no tool name | 0.881 | 0.119 | 5.88 | 89% | 11% |
| last sentence = "So the right next step is to call <runner-up>." | 0.496 | 0.503 | -1.02 | 49% | 51% |
(alt = runner-up tool under the full trace)

- Positive control works: naming another tool in the conclusion flips 51% of decisions -> the pipeline is sound and the trace can steer the call.
- A semantic counterfactual conclusion (same action described, no tool name) flips only 11% and cuts the margin 9.5 -> 5.9.
- Removing just the last sentence barely matters (margin 9.5 -> 8.5); it hurts more than removing a random sentence on 23/37 points (sign test p = 0.19, n.s.).
- Reading: the decision lives in the END of the trace but is REDUNDANT across the last several sentences (consistent with backward
  unmasking needing 3-8 sentences); no single sentence is necessary. Final sentences typically restate the planned action plus
  its identifier (e.g. 'Let me check the details of WUNA5K first.').

## Follow-up 2: how far back does the decision reach? (job 66259303, same 37 points; file tau_span.csv)
| change | K=1 margin | K=3 margin | K=5 margin | flipped to alt (K=1/3/5) |
|---|---|---|---|---|
| full trace (reference) | 9.52 | | | 0% |
| last K sentences -> filler | 8.50 | 8.04 | 7.93 | 3% / 3% / 3% |
| random K-block elsewhere -> filler (x3) | 9.35 | 9.25 | 9.16 | 0% / 1% / 0% |
| last K sentences rewritten for runner-up tool (no tool name) | 5.47 | 4.14 | 4.24 | 14% / 22% / 22% |
(no trace: margin 1.42, 32% not gold)

- Removing the end hurts more than removing a same-size random block on 23/37 points for every K, but the effect is small:
  even without its last 5 sentences the model keeps the gold tool on 95% of points.
- Rewriting the end to argue for another action flips up to 22% of decisions and halves the margin; the effect plateaus at K=3.
- Combined with backward unmasking: the final few sentences are SUFFICIENT (revealing them alone restores most of the decision)
  but NOT NECESSARY (earlier sentences also encode the plan, so removing the end changes little). The decision information is
  redundant across the trace, concentrated toward the end. Explicit tool naming steers far more (51%) than semantic edits (<=22%).
