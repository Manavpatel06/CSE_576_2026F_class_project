
# RQ2 pilot: backward unmasking (Qwen3-14B, Oct 15 2026)



## Setup

- 14 hand-built airline decision points (real tau2 airline policy + 14 tools); model kept the 13 where it picked the gold tool (dp12 `calculate` answered in text).

- Trace = Qwen3-14B thinking output; tool names stripped (-> [TOOL]); split into sentences.

- Reveal k sentences backward (from end), forward (from start), random (3 seeds); hidden sentences -> length-matched "..." filler (token count constant).

- Metrics: P(gold tool) over 14 tools, log-odds margin (gold vs best other), KL(full || masked). Jobs 65723674 (traces), 65724245 (scoring).

- Files: unmask.csv, traces.jsonl, rq2_pilot.png, rq2_summary.txt



## Results

1. Ceiling effect: P(gold) ~1.000 in every condition, incl. no trace (1.000) and all-filler (0.995).

   Mean margin ~13 log-odds everywhere: full 13.22, no trace 13.50, all-filler 12.91.

   -> On easy decisions the trace is not load-bearing ("trace doesn't matter" outcome); 7/13 points have a higher margin WITHOUT the trace.

2. Exception, dp01_lookup_user (cancel request, only user id given): margin full 15.62 vs filler 2.75 vs none 5.50.

   Backward needs 1 sentence to reach 90% of full margin, forward needs 4 of 14 -> the concluding sentence carries the decision.

3. dp13_change_flights: full 15.13 vs filler 12.00 vs none 11.00; k90 backward 5 / forward 6 of 18.

4. Mean margin curves: backward above forward early; forward dips below the all-filler baseline after the first sentences.



## Caveats

- n = 13, hand-built points (not tau3 snapshots); "..." filler may not be neutral; margin differences small vs ~13 baseline.



## Next

- Run on Amrit's tau3 snapshots, focusing on unstable/ambiguous points where P(no trace) < 1.

- Positive control: rewrite the conclusion sentence to imply another tool.

- Alternative filler; score tool + arguments; migrate to the CSE 576 account.

