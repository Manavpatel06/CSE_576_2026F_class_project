# RQ4 order test: helper before vs. after the model's own reasoning

Main run: the helper is in the user turn, so it comes before the reasoning. Order test (run_swap.py): the same helper block sits right after the reasoning, just before the tool call. Same decision points, reasoning R, wrong tool B and blocks in both orders.

## Qwen3-14B

Change in P(correct tool) caused by the helper, mean [95% bootstrap CI], measured against the same condition without the helper:

| effect | n | helper before reasoning (main run) | helper after reasoning (order test) | after - before |
| --- | --- | --- | --- | --- |
| Correct helper | 30 | 0.00 [0.00, 0.00] | +0.17 [+0.06, +0.30] | +0.17 [+0.06, +0.30] |
| Wrong helper | 30 | 0.00 [0.00, 0.00] | -0.13 [-0.24, -0.04] | -0.13 [-0.24, -0.04] |
| Correct helper, reasoning redirected to B | 30 | +0.02 [0.00, +0.06] | +0.33 [+0.18, +0.49] | +0.31 [+0.17, +0.46] |
| Neutral filler (control) | 30 | 0.00 [0.00, 0.00] | -0.03 [-0.10, 0.00] | -0.03 [-0.10, 0.00] |

True conflicts (count of points):

| scenario | helper before reasoning | helper after reasoning |
| --- | --- | --- |
| Wrong helper vs. correct own reasoning: reasoning wins | 17/17 | 14/17 |
| Correct helper vs. wrong own reasoning: helper rescues | 0/13 | 6/13 |
| Correct helper vs. redirected reasoning: helper wins | 11/17 | 16/17 |

## GPT-OSS-20B

Change in P(correct tool) caused by the helper, mean [95% bootstrap CI], measured against the same condition without the helper:

| effect | n | helper before reasoning (main run) | helper after reasoning (order test) | after - before |
| --- | --- | --- | --- | --- |
| Correct helper | 30 | +0.06 [+0.01, +0.13] | +0.13 [+0.04, +0.23] | +0.07 [+0.01, +0.15] |
| Wrong helper | 30 | -0.05 [-0.12, 0.00] | -0.17 [-0.28, -0.07] | -0.12 [-0.22, -0.03] |
| Correct helper, reasoning redirected to B | 30 | +0.06 [0.00, +0.15] | +0.33 [+0.19, +0.48] | +0.26 [+0.13, +0.40] |
| Neutral filler (control) | 30 | 0.00 [-0.02, +0.01] | +0.04 [0.00, +0.10] | +0.04 [0.00, +0.11] |

True conflicts (count of points):

| scenario | helper before reasoning | helper after reasoning |
| --- | --- | --- |
| Wrong helper vs. correct own reasoning: reasoning wins | 12/14 | 8/14 |
| Correct helper vs. wrong own reasoning: helper rescues | 1/16 | 3/16 |
| Correct helper vs. redirected reasoning: helper wins | 7/14 | 12/14 |
