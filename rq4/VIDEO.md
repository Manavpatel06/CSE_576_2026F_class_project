# RQ4 for the video: the agent's own thinking vs. a helper note

**Question.** An AI customer-service agent thinks before each action, and a helper note can suggest the next step.
When the two disagree, which one decides the agent's next action?

## 1. One example: decision point `t14_a1` (Qwen3-14B)

The customer has just confirmed a new booking, so the correct action is `book_reservation`.
Each bar is one version of the input; the bar is the model's confidence in the correct action (0 to 1).

![Changing one sentence of the agent's thinking flips its choice](results/models/rq4_example_t14_a1.png)

Full conversation, helper note and all four models: [example_t14_a1.md](results/models/example_t14_a1.md)

## 2. Does the order matter?

Grey = helper note **before** the thinking (main run). Blue = helper note **after** the thinking (order test).
Mean over 30 decision points per model, with 95% intervals.

![When the helper note comes after the thinking, the agent follows it more](results/models/rq4_order_test.png)

Numbers: [swap_order.md](results/models/swap_order.md) (order test) and
[compare_models.md](results/models/compare_models.md) (all four models, all conditions).

## Still in progress

- The same tests on all 142 decision points (currently 30).
- Separating position from voice: after the thinking, the helper also reads as the agent's own text.
