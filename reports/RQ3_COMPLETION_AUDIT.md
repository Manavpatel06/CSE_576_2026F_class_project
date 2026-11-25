# RQ3 completion audit

## Corrected user-v2 Qwen3.6 output inspection

Direct inspection of array 2364191's Qwen3.6 completion confirms one valid
reasoning boundary and explanatory prose followed by a single fenced JSON
action naming `get_user_details` with the supplied user ID. The blank historical
agreement field reflects strict whole-response JSON parsing, not an absent tool
choice. The new audit recovers a single fenced JSON object and records
`valid_tool_json_with_prose` with `json_only_compliant=false`. Multiple code
blocks or additional name-field candidates outside the block are rejected.
This audit repair does not change trace tokens, candidate probabilities or old
artifacts. No GPU rerun is required solely for this formatting diagnosis.

## Native-template evidence and protocol repair

The supplied native-template probe confirms that Phi replaces our system message
with its own default instructions. The rendered text lacks our supplied task
instruction. In the actual v1 driver the airline policy was also carried only
in that system message, so the template route drops it too. Phi's old result
cannot support an intended-policy model-family comparison. Its clarification
response is not evidence of poor policy-following under the intended prompt.
Qwen3.6 already prefills the opening reasoning marker, and `thinking_prefix`
does not duplicate it. The observed repeated boundaries came from generation.

The opt-in `user-v2` protocol puts the shared policy, output instructions and
frozen task data in user content for every model while retaining each native
chat template. Instructions avoid literal reasoning delimiters and placeholder
tool-name examples. Rendering must preserve all three content blocks or fail.
The CPU `check-templates` command verifies actual frozen input through the
pinned tokenizers. Each GPU run saves its rendered prefix and checks. The
existing registry pins weights/software/input data; the new protocol is named
separately in run metadata and must not be pooled with v1 outputs.

Prepared next pilot: one shared point per model, greedy decoding, seed 0, cap
4096 for all three models, unchanged BF16/full-sequence scoring and deletion
controls. This changes prompt and budget relative to v1 and does not isolate
their individual effects. No new GPU execution or template preflight success
is claimed yet. A valid trace without a JSON action remains visible; an
ambiguous trace is excluded explicitly. Do not increase budgets automatically
to rescue excluded samples.

Evidence: Punarva supplied the saved t1_a0 completion excerpts from Sol after
the one-point family pilots. This is an output inspection, not a new GPU run.

## Qwen3.6-27B

The generation completed in 953 tokens without hitting its cap. Its eventual
JSON selects `get_user_details` with user ID `raj_sanchez_7340`. However, the
completion includes a closing reasoning marker quoted from the instructions,
additional closing markers, and a restarted reasoning block. The old parser
split at the first closing marker and then found both an example name and the
actual tool name in the remainder. This explains the missing parsed tool name.
It also makes the trace used for compression ambiguous. Do not repair the
historical result by merely filling in its generated-tool field: a new, clean
reasoning trace and scoring run are needed. Preserve the old artifacts.

## Phi-4-reasoning

The sampled generation completed in 3,280 tokens without hitting its cap.
After reasoning, it produced disclaimers and asked for a reservation ID or
permission to look up reservations. It did not output the requested tool JSON.
This is not just a missed JSON tool name. Do not infer an executed tool from
its prose or label the clarification acceptable without policy review.
Its forced-prefix candidate scores remain diagnostic measurements, not evidence
of a successful freely generated tool call.

## Repair and validation

`rq3/family_pilot.py` now requires one unambiguous closing reasoning marker,
rejects unexpected additional opening markers, and parses a complete JSON
action rather than searching for name fragments in prose. It permits arguments
and the observed trailing chat end marker. A complete trace with no JSON action
remains visible with a null generated tool; it is not silently filtered by
gold correctness. Future generation records include the audit.

Run the read-only CPU audit on Sol after pulling the updated branch:

```bash
"$HOME/envs/rq3-tests/bin/python" scripts/rq3_audit_completions.py \
  artifacts/rq3-family-1438007/qwen14 \
  artifacts/rq3-family-1438007/qwen27 \
  artifacts/rq3-phi-diagnostic-1524478
```

This reads original generations and candidate lists without loading weights,
changing historical artifacts, or rerunning scores. Inspect all three audit
outputs before choosing the next generation protocol. Do not expand population
coverage until the reasoning-boundary and action-format issues are resolved.
