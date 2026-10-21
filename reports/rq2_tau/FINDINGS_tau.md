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
