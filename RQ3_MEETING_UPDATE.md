# Updates — Punarva (RQ3: Trace Compression)

Latest local-clone status: see [LOCAL_CLONE_STATUS.md](LOCAL_CLONE_STATUS.md). The local RQ3 branch now exists. Manav's actual scorer and 81 traces (37 successful) were found; three generated input files remain missing. The new rq3.from_rq2 importer has offline checks; no live GPU result is claimed.

**Alignment:** Updated the implementation defaults to Qwen3-14B and changed the
primary plan to reuse the team's frozen gold-replay decision points. This path
needs no user simulator once the shared inputs are available.

**Methods:** Half- and quarter-length reasoning using beginning truncation,
end-preserving truncation, random deletion, and separate-model summaries.
TokenSkip remains pending a compatible implementation/checkpoint.

**Controls:** Natural-length versus length-matched filler; beginning/end/random
controls matched to each summary's actual token count.

**Scoring:** Exact shared prompt and candidate-token support, plus an interface
for the team scorer and checks against exported source baseline probabilities.
Gold-next-tool probability is kept separate from probability over reviewed
acceptable-tool sets. Argument correctness is outside the current comparison.

**Validation:** 27 offline checks passed. No live Qwen/Sol runs or RQ3 benchmark
results yet; compatibility with Prem's actual files is not yet verified.

**Next:** Obtain Prem's snapshot/scorer export, finish mapping to its real schema,
verify one-point baseline parity on Sol, run compression comparisons on the same
points, and produce graphs for the midterm report.

## Short spoken update

I've updated the RQ3 code to target Qwen3-14B and reuse the team's shared decision
points. The comparisons now include keeping the end of the trace, alongside
beginning truncation, random deletion and summarization. I've also added support
for preserving the shared prompt and candidate tokens, with checks against the
original scorer. The offline checks pass, but I don't have experimental results
yet. My next step is to get the actual shared files, verify the scoring matches,
and run the compression comparisons on Sol.
