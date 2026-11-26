# RQ3 five-context per-point tool switches

Evidence: Punarva's supplied read-only extraction of original/no-trace/first/end
top-scored tools from array 2367397. All 60 deterministic rows were inspected:
five points times six conditions times two models. Seed-level random-deletion
rows and per-point probabilities were not included in this extraction.

## Qwen3-14B: gold matches by point

Each check means the scored top tool matches the benchmark gold tool, not that
arguments or the complete task were evaluated.

| Point | Gold | Full | None | First half | End half | First quarter | End quarter |
| --- | --- | --- | --- | --- | --- | --- | --- |
| t1_a0 | get_user_details | Yes | Yes | Yes | Yes | Yes | Yes |
| t32_a0 | get_user_details | Yes | No | No | Yes | No | Yes |
| t41_a2 | get_reservation_details | Yes | No | Yes | Yes | No | Yes |
| t43_a1 | get_reservation_details | No | Yes | Yes | No | Yes | No |
| t45_a0 | get_reservation_details | Yes | No | Yes | Yes | No | Yes |

Specific switches:

- t32_a0: full/end retention select `get_user_details`; no trace and first
  quarter select `search_direct_flight`; first half selects
  `get_reservation_details`.
- t41_a2 and t45_a0: full/end retention and first half select
  `get_reservation_details`; no trace and first quarter select
  `cancel_reservation`. Policy/argument consequences are not adjudicated here.
- t43_a1: full/end retention select `transfer_to_human_agents`, which differs
  from benchmark gold `get_reservation_details`. No trace and beginning
  retention at either ratio select the gold tool. End retention preserves the
  original mismatch rather than repairing it.
- t1_a0 remains gold-matching across all six inspected conditions.

End-quarter preservation of 5/5 therefore comprises four preserved gold choices
and one preserved non-gold choice. First-quarter preservation is only 1/5, but
gold accuracy is 2/5 because it changes t43_a1 to gold while disrupting three
originally gold choices. First-half gold accuracy equals the baseline's 4/5,
yet it fixes t43_a1 and loses t32_a0. Equal aggregate accuracy hides these
different errors. No-trace gold accuracy is 2/5 with just 1/5 original-choice
preservation, for the same reason.

## Qwen3.6-27B

All five points select their respective gold tool in all six deterministic
conditions. The aggregate random-deletion summary separately reports 100%
gold-tool accuracy/preservation, but individual random rows have not yet been
inspected. The same tool-name decision can have different probabilities.

## Interpretation and next evidence

### Exact sanitized quarter spans inspected

Punarva decoded the saved Qwen14 t43_a1 trace IDs with the pinned tokenizer,
using the experiment's `compress` function at ratio 0.25. Both first and last
quarters contain exactly 432 tokens. These are the retained token spans, not
character-based approximations of the raw completion.

The first quarter retains the returned reservation IDs and the route of
inspecting their details, although it also starts to question efficiency. It
ends mid-sentence. Its scored top tool is the gold reservation lookup. The last
quarter begins mid-sentence, repeatedly argues that the agent cannot proceed
without the reservation ID, and concludes that human transfer is needed. Its
scored top tool is human transfer, matching the full trace's non-gold choice.

Literal function names in both spans appear as `[TOOL]`. Descriptive phrases
such as transfer to a human agent remain intact. Therefore the sanitizer removes
literal tool-name strings, not all semantic action cues or answer-like content.
The decision difference cannot be explained by different retained-token counts
in this first-versus-last-quarter comparison. It still does not isolate an
individual sentence, eliminate all boundary/coherence effects, or establish
faithfulness of the model's internal computation. No-trace versus trace
comparisons additionally change total prompt length and suffix position.

This is a concrete case where retaining 25% of a trace preserves the original
decision but preserves an existing error. A correctness-aware compression
evaluation must report the gold match alongside original-tool preservation.

### t43_a1: raw generation and pinned context inspected

The supplied raw completions were compared against the frozen t43_a1 context
and pinned policy. The user requested cancellation of a particular ATL-to-JFK
flight, and a prior user-profile lookup returned six reservation IDs. The policy
instructs the agent to help locate an unknown reservation using available tools,
permits one tool call at a time, and limits human transfer to requests outside
the scope of the agent's actions. A sequence of reservation lookups is compatible
with a one-call-at-a-time restriction; it does not require simultaneous calls.

The 14B trace initially identifies the available plan: inspect reservation
details for the returned IDs. It later treats multiple lookups as potentially
infeasible and returns repeatedly to asking for an ID or transferring. Its final
JSON selects human transfer with a summary claiming it lacks the capability to
find the reservation from the flight information. This overlooks the indirect
lookup route it had already identified. This is a qualitative error diagnosis
grounded in the supplied context/policy, not a formal acceptable-action annotation.

The 27B trace retains the sequential lookup plan and selects reservation lookup
for the first returned reservation ID. Its final response includes prose plus
one JSON code block. The selected tool matches benchmark gold; tool arguments
and resulting environment effects have not been evaluated by the scorer.

This supports a hypothesis of late escalation reasoning steering the 14B
decision: full/end-retained scoring favors transfer, whereas no-trace and
beginning-retained scoring favor reservation lookup. It does not isolate a
specific causal sentence. Scored traces strip tool-name mentions, whereas the
raw completions contain them. The exact sanitized quarters were subsequently
inspected as documented above; sentence-level interventions remain unperformed. Removing
75% of the trace can preserve an existing mistake as well as a correct choice.

These observed switches support keeping original-tool preservation and gold
correctness as separate measures. They do not by themselves identify which
policy sentence or token caused a switch. The t43_a1 context and traces have
now been inspected, supporting the qualitative diagnosis above without causal
localization or formal acceptable-action annotation. Gold mismatches remain benchmark-label comparisons,
not reviewed acceptable-action labels. Inspect t32_a0 and the two cancellation
switches next, including exact retained tokens and random seed results.

The small convenience cohort covers five tasks and two gold tool types.
This remains preliminary error analysis, not full-task reliability or a
general compression guarantee.
