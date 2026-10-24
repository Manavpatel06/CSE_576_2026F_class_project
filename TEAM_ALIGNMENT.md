# RQ3 alignment — October 23, 2026 team updates

Latest local-clone status: see [LOCAL_CLONE_STATUS.md](LOCAL_CLONE_STATUS.md). The local RQ3 branch now exists. Manav's actual scorer and 81 traces (37 successful) were found; three generated input files remain missing. The new rq3.from_rq2 importer has offline checks; no live GPU result is claimed.

This file separates the team's reported progress from this package's verified
local implementation. Sources: the four meeting screenshots and Manav's earlier
RQ2 update supplied in this conversation. Prem's fork is unavailable, but Manav's actual source is now present in the local clone.

| Area | Team direction/report | Updated RQ3 implementation |
| --- | --- | --- |
| Focus | RQ1–4; Ishita may move from RQ5 toward another RQ | RQ3 remains compression; no new full-reliability run required |
| Model | Prem/Manav/Ishita use Qwen3-14B | All evaluated-model defaults changed to Qwen3-14B |
| Data | Prem reports 43 airline tasks / 142 real gold-replay points | Shared import contract added; actual data not obtained |
| Simulator | Prem's frozen-point route uses no user simulator | Primary workflow has no simulator dependency |
| Trace hygiene | Prem reports tool names/arguments stripped | Requires declared upstream recipe and review; no fabricated cleaning |
| Candidate choices | 14 airline tool names initially | Exact exported candidate IDs/order required; arguments remain outside score |
| Scorer | Prem reports a fast prefill scorer checked against full forward | Trusted scorer factory interface plus exported-baseline parity checks; actual adapter pending source |
| RQ2 finding | Manav reports strongest recovery from end reveal | Suffix truncation added at 1/2 and 1/4, including matched-summary controls |
| Full baseline | Ishita reports 50 tasks x 4 trials | Existing four-trial grouping supported; no duplicate baseline launched |
| Gold vs acceptable | Gold-next-tool references are available in the shared design | Gold reference probability separated from reviewed acceptable-tool q |
| Probability estimates | Ishita samples 20 responses to estimate q0 | Teacher-forced candidate scores remain separately labeled; estimators not pooled |
| Our validation | No team RQ3 results provided | 27 offline checks pass; zero Qwen/GPU/benchmark runs here |

## What still must happen

1. Get the actual branch ZIP or source/scorer and snapshot export from Prem.
2. Inspect real field names and exact prompt/candidate token construction.
3. Complete the manifest/adapter from those files; verify original distributions
   on Sol using the same model revision, precision and preprocessing.
4. Run matched compression conditions on the shared population and record graphs,
   labeling coverage, exclusions and actual results.
5. Copy code into Punarva's real Git branch and push before the meeting.

A local RQ3 branch was created and Manav's committed reference traces were exported locally. No full model-input snapshots were assembled, no message/push was made, and no live compatibility result is claimed. TokenSkip remains pending
a compatible genuine checkpoint/procedure.
