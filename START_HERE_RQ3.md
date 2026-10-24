# RQ3 — updated to the team's shared-replay direction

Latest local-clone status: see [LOCAL_CLONE_STATUS.md](LOCAL_CLONE_STATUS.md). The local RQ3 branch now exists. Manav's actual scorer and 81 traces (37 successful) were found; three generated input files remain missing. The new rq3.from_rq2 importer has offline checks; no live GPU result is claimed.

**Your question:** How much reasoning can be removed while preserving the
next-tool decision?

The primary workflow now uses **Qwen3-14B and shared frozen decision points**.
It does not require a user simulator or new full trajectories. The independent
collector is retained only as an optional fallback.

## Completed locally

- Qwen3-14B defaults.
- 50% and 25% token budgets: beginning truncation, end-preserving truncation,
  random deletion, and separate-model summaries.
- Exact-length beginning/end/random controls for summaries and imported outputs.
- Natural-length and filler-padded conditions.
- Shared-export inspection and explicit field mapping, preserving original
  context and candidate token IDs. No guessed Prem schema.
- Optional team-scorer factory interface and baseline parity checks.
- Separate gold-next-tool probability and reviewed acceptable-tool probability.
- CSV/graphs; four-trial task-grouping defaults matching Ishita's stated cutoffs.
- 27 passing offline tests. No real Qwen/Sol results yet.

## Next dependency

We need Prem's actual snapshot export and scorer code from
`rq4-helper-vs-reasoning`, including model/tokenizer revisions, trace-cleaning
procedure, exact candidate serialization, and original baseline scores.
GitHub access to that fork and the class repo is still unavailable in this chat.
No real shared snapshots have been imported or tested.

Ask Prem for the files using [this draft](REQUEST_SHARED_FILES.md).
The updated [run guide](rq3/README.md) explains how to inspect the real schema,
fill a manifest, and run a one-snapshot GPU smoke check before the full comparison.

For your meeting, use [RQ3_MEETING_UPDATE.md](RQ3_MEETING_UPDATE.md).
It distinguishes implementation work from experiments and team-reported results.

## Where the code is

The updated working copy is in this extracted package. Your original source
folder is unchanged. A local RQ3 branch now exists in the writable clone. A local commit is prepared for transfer. No remote push, pull request or team message has been made.

Copy `rq3/`, `tests/test_rq3*.py`, and `scripts/rq3.sh` into your branch of the
real class clone. Add `.venv-rq3/`, `artifacts/`, `rq3-results/`, and
`.pytest_cache/` to its `.gitignore`. Do not overwrite your teammates' files.

For laptop/GitHub/Sol authentication and CPU test jobs, follow [SOL_GITHUB_SETUP.md](SOL_GITHUB_SETUP.md).
