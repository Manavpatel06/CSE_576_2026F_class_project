# Local clone inspection and next input

A local working copy of the supplied OneDrive clone was created at
`C:\Users\Admin\Documents\Codex\2026-10-20\new-chat\work\team-local-clone`.
Git was unable to access the OneDrive location directly. The original is unchanged.

Working branch: `punarva/rq3-trace-compression`, created from local `main`
at `997a98c` (the real cloned main, with history). Nothing has been pushed.

The clone has remote-tracking branches `Amrit`, `Manav`, `ishita`, and
`setup/tau3-benchmark`; Prem's fork branch is not in this clone.

Manav's actual source at `d05908538a537c61e7c21e0d5fe820eb5facd55e` includes:

- `scripts/rq2_tau/rq2_unmask.py`: original prompt builder, sanitizer and cached scorer.
- `reports/rq2_tau/tau_traces.jsonl`: 81 saved traces; 37 with `ok=true`.
- Screening/unmasking results and cached task openers.

It does **not** commit the generated `tau_decision_points.jsonl`, `tau_tools.json`,
or `tau_policy.md`. These three files are needed to reproduce the actual model
inputs. Traces/results alone cannot reconstruct the real tool-output history.

Ask Manav for those three files from the same RQ2 run (or Prem for equivalent
full inputs). No new user simulation or trace generation is needed for this route.

`rq3/from_rq2.py` now imports the inspected actual RQ2 format. It preserves the
full original prompt tokenization, uses RQ2's exact tool-name-plus-quote choices,
joins by point ID and gold reference, and selects the same 37 successful traces.
The import has offline fixture tests; actual tokenizer/GPU parity is pending.

Important correction from code inspection: **Manav strips tool names and their
spaced/hyphenated variants, but preserves identifiers/argument mentions**. This is
different from Prem's slide description. We record that difference rather than
pretending both cleaning procedures are the same.

Run on Sol with the same chosen Qwen3-14B revision:

```bash
python -m rq3.from_rq2 \
  --points /path/to/tau_decision_points.jsonl \
  --tools /path/to/tau_tools.json --policy /path/to/tau_policy.md \
  --traces artifacts/rq2-reference/tau_traces.jsonl \
  --source-scorer artifacts/rq2-reference/rq2_unmask.py \
  --source-commit d05908538a537c61e7c21e0d5fe820eb5facd55e \
  --revision ACTUAL_40_HEX_MODEL_REVISION \
  --output artifacts/rq2-shared-snapshots.jsonl
python -m rq3.cli evaluate --snapshots artifacts/rq2-shared-snapshots.jsonl \
  --limit 1 --output artifacts/rq3-rq2-smoke.jsonl
```

The editable trace span comprises tokens intersecting the sanitized trace. A
boundary token can include adjacent whitespace. Natural/padded deletion is
performed in token space; an empty-trace deletion is not claimed to be identical
to RQ2's separately retokenized empty-string baseline.

The historical RQ2 model revision is not recorded in its committed results.
Input construction can be matched exactly, but numeric equivalence to historical
GPU results must be checked and any unknown provenance disclosed.
