# RQ4 order test: GPT-OSS-20B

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
