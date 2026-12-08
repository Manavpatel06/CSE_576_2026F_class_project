# RQ1: Does the next tool call depend on the content of the trace?

Code, data and results for RQ1 of the CSE 576 project report (Section 5). With the conversation
context fixed at a τ²-bench airline decision point, Qwen3-14B writes 8 independent reasoning
traces, and we score the probability of each of the 14 airline tools after every trace. A second
experiment cuts each trace to its first 25 / 50 / 75 % and scores the tool again, to see when the
decision forms.

The committed traces and scores reproduce every RQ1 table and figure on a CPU in a few seconds.
Re-running the model needs an A100 80GB GPU (we used ASU Sol).

## Layout

```
rq1_trace_draws/
├── README.md
├── points.json                     the 30 RQ4 decision points used here (from select_points.py)
├── inputs/
│   ├── snapshots.jsonl             frozen decision-point contexts (from the RQ4 pipeline)
│   └── rq4_scores.csv              RQ4 reference scores, used to validate the scorer
├── vendor/
│   ├── common.py                   copy of the shared RQ4 prompt builder and tool scorer
│   └── airline_replay.json         airline tool schemas and policy used by common.py
│
├── select_points.py                assigns the 30 points a run order
├── sample_traces.py                samples N reasoning traces per point        (GPU)
├── score_traces.py                 scores the next tool after each trace        (GPU)
├── prefix_traces.py                scores the next tool after trace prefixes    (GPU)
├── analyze.py                      per-point summaries and figures              (CPU)
├── extra_breakdown.py              wrong-tool breakdown                         (CPU)
├── rq1_report_stats.py             Table 1 of the report                        (CPU)
├── analyze_prefix.py               prefix curves and the re-score check         (CPU)
├── prefix_report_stats.py          Table 2 of the report                        (CPU)
├── make_prefix_figure.py           report figure                                (CPU)
├── test_*.py                       offline unit tests (no GPU, no model)
├── run_main.sbatch                 validate scorer, sample and score (Qwen3-14B)
├── run_prefix.sbatch               prefix experiment (Qwen3-14B)
│
├── traces.jsonl                    240 sampled traces (19 marked truncated)
├── scores.jsonl                    tool scores: context only, RQ4 stored trace, each sampled trace
├── prefix_scores.jsonl             tool scores after each prefix (221 traces x 4 cuts)
├── analysis_14b_no_truncated/      summary.json, per_point.csv, extra_breakdown.txt, report_stats.txt
└── analysis_prefix/                analyze_prefix.py output, report_stats.txt and the report figure
```

## Dependencies

- Python 3 with `torch`, `transformers` and `accelerate` for the GPU steps (we used the
  `genai25.09` environment on ASU Sol).
- `matplotlib` for the figures.
- The analysis scripts and tests use only the Python standard library.

## Data

No download is needed to reproduce the results: the inputs and all model outputs are committed.

- `inputs/snapshots.jsonl` and `inputs/rq4_scores.csv` come from the RQ4 pipeline on the `Prem`
  branch (`rq4/`, commit `4c96f90`), which replays the gold action sequences of the τ²-bench airline domain.
- `vendor/common.py` and `vendor/airline_replay.json` are copies of the RQ4 prompt builder, scorer
  and airline configuration, so that RQ1 scores exactly as RQ4 does.
- Model weights (`Qwen/Qwen3-14B`) are downloaded from Hugging Face into `HF_HOME` on a login
  node; the jobs run with `HF_HUB_OFFLINE=1`.

## Reproduce the report from the committed results (CPU)

Run from this folder:

```bash
python rq1_report_stats.py . > analysis_14b_no_truncated/report_stats.txt      # Table 1
python analyze.py --drop-truncated --outdir analysis_14b_no_truncated           # per-point summaries
python extra_breakdown.py > analysis_14b_no_truncated/extra_breakdown.txt       # wrong-tool counts
python prefix_report_stats.py > analysis_prefix/report_stats.txt                # Table 2
python analyze_prefix.py                                                        # prefix curves, re-score check
python make_prefix_figure.py                                                    # report figure
python -m unittest discover                                                     # offline tests
```

`analyze.py` also writes plots and an annotation sheet that the report does not use. Without
`--drop-truncated --outdir ...` it writes to `analysis/`, which is ignored.

## Re-run the experiments (GPU, ASU Sol)

From the folder that contains `rq1_trace_draws/`:

```bash
export HF_HOME=/scratch/$USER/hf_cache
mkdir -p rq1_trace_draws/logs
sbatch --export=ALL,ENVNAME=genai25.09 rq1_trace_draws/run_main.sbatch     # traces.jsonl, scores.jsonl
sbatch --export=ALL,ENVNAME=genai25.09 rq1_trace_draws/run_prefix.sbatch   # prefix_scores.jsonl
```

Both jobs are resumable: if one reaches the time limit, submit it again and it continues. Sampling
uses a fixed seed per point and draw (20000 + 100 x the point's index among the sorted ids + draw), temperature 0.6, top-p
0.95, top-k 20 and a 1,536-token thinking cap. `run_main.sbatch` first checks the scorer against
`inputs/rq4_scores.csv` and skips scoring if the check fails.

## License and notices

The code, scripts and result files in this folder are released under the MIT License in the
repository's root `LICENSE` file. The license does not cover the third-party material below,
which keeps its own terms:

- Qwen3-14B weights (Qwen team) are not redistributed here; see their model
  cards on Hugging Face for their license.
- τ²-bench (Sierra Research) supplies the airline tasks, tools and policy; see its repository for
  its license.
- `vendor/` contains team code from the RQ4 pipeline on the `Prem` branch.

© 2026 Venkatesh Mishra  
Developed as a course project for CSE 576: Topics in NLP, Fall 2026, at Arizona State University.  
Course instructor: Dr. Vivek Gupta.
