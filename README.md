# Decoding Causal Attribution in the "Reasoning Traces" of Language Agents

CSE 576 (Topics in NLP), Fall 2026, Arizona State University.

Language agents write a private reasoning trace before each tool call. This project asks which parts of that trace, and of any helper context we inject, actually decide the next tool call. We freeze an agent conversation right before a tool call on the airline domain of τ²/τ³-bench, edit only the trace or the injected context, and measure how the probability of the correct next tool changes.

## Research questions and where the code is

Each research question was developed on its own branch. `main` holds the shared benchmark setup.

| RQ | Question | Owner | Branch | Start here |
| --- | --- | --- | --- | --- |
| Setup | Pinned τ²/τ³-bench install and offline verification | Amrit | `main`, `Amrit` | [`SETUP.md`](SETUP.md) |
| RQ1 | Does the next tool call depend on the content of the trace? | Raveena | `raveena` | `rq1_trace_draws/README.md`, `experiments/EXPERIMENT.md` |
| RQ2 | Which part of the trace decides the tool call? (backward unmasking) | Manav | `Manav` | `RQ2_README.md` |
| RQ3 | How much of a trace can be compressed before the decision changes? | Punarva | `punarva/rq3-trace-compression` | `README.md`, `rq3/README.md` |
| RQ4 | Does the model's own reasoning or an injected helper block steer the decision? | Prem | `Prem` | `rq4/README.md` |
| RQ5 | Do local probability changes carry over to full-task reliability? | Ishita | `ishita` | `README.md` on that branch |

To look at a branch: `git fetch origin && git checkout <branch>`.

## Dependencies

- Python 3.12 (benchmark environment, verified with 3.12.13).
- τ²-bench / τ³ release, pinned to `tau2==1.0.1` at commit `4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699` ([sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench)). The upstream dependency lock and 45 data-file checksums are in [`benchmark.lock.json`](benchmark.lock.json).
- `websockets==15.0.1` ([`requirements-compat.txt`](requirements-compat.txt)), needed because the pinned text CLI imports a voice module.
- `uv` (an existing install, or `uv==0.12.23` installed locally by the bootstrap script).
- Experiment code (on the RQ branches): PyTorch, Hugging Face `transformers`, `accelerate`, `huggingface_hub`, `numpy`, `pandas` and `matplotlib`. Exact versions and environment scripts are listed in each RQ's README (for example `rq3/requirements.txt`, `home_env.sbatch` and `rq4/download_models.sbatch`).
- Hardware: model runs used one NVIDIA A100 80GB GPU on ASU Sol through Slurm. The analysis and table scripts run on CPU from the committed results.

## Obtaining the data

The benchmark data is not stored in this repository. The bootstrap script downloads the pinned τ²-bench release (airline, retail, telecom and mock domains) into `vendor/tau2-bench` and checks it against the checksums in `benchmark.lock.json`:

```bash
bash scripts/bootstrap.sh       # installs the pinned benchmark in its own virtual environment
bash scripts/tau2.sh --help
bash scripts/check_setup.sh     # offline verification, writes reports/setup-verification.json
```

Our experiments use the airline domain (50 tasks, 14 agent tools). The decision points come from the 43 airline tasks that have ground-truth actions: each task's gold actions are replayed against a fresh airline database to record the real tool outputs, which gives 142 frozen decision points. The exported points, snapshots and model traces used in the report are committed on the RQ branches (for example `reports/rq2_tau/inputs/` on `Manav` and `rq1_trace_draws/inputs/` on `raveena`), so the report tables can be rebuilt without regenerating them. Model weights are downloaded from Hugging Face at pinned revisions (see `reports/rq2_tau/multi_model/MODEL_REVISIONS.txt` on `Manav` and `rq4/download_models.sbatch` on `Prem`).

## Running the code and reproducing the main results

1. Install and verify the benchmark on `main` with the three commands above.
2. Check out the branch for the research question and follow its README. The main entry points are:
   - **RQ1** (`raveena`): `sbatch rq1_trace_draws/run_main.sbatch` and `run_prefix.sbatch` sample and score traces on the GPU; `analyze.py`, `rq1_report_stats.py` and `prefix_report_stats.py` rebuild the report tables on CPU from the committed scores.
   - **RQ2** (`Manav`): `scripts/rq2_tau/` builds the decision points (`make_tau_points.py`, `build_tau_snapshots.py`), runs backward/forward/random unmasking (`rq2_unmask_full.py`, and `rq2_unmask_xfam.py` for gpt-oss-20b and Nemotron), the controls (`rq2_control.py`, `rq2_span.py`) and the summaries and plots (`analyze_multi.py`, `plot_rq2.py`). The Slurm job files are in the same folder and the results are in `reports/rq2_tau/`. Section 6 of `RQ2_README.md` lists the jobs in order.
   - **RQ3** (`punarva/rq3-trace-compression`): the `rq3` package and the `scripts/rq3_*.sbatch` jobs; final results are in `reports/RQ3_FINAL_RESULTS.md`.
   - **RQ4** (`Prem`): `sbatch rq4/run_rq4.sbatch` for Qwen3-14B, and `sbatch --export=ALL,MODEL=<model> rq4/run_rq4_models.sbatch` for the other models after `rq4/download_models.sbatch`; summaries are in `rq4/results/`.
   - **RQ5** (`ishita`): `scripts/bucket_tasks.py`, `scripts/score_q0.py` and `scripts/analyze_arg_consistency.py`; outputs are in `reports/`.
3. On Sol, edit the `#SBATCH -A` account, output paths and `cd` lines in the job files to match your own allocation.

## License

The code and documentation in this repository are released under the MIT License; see [`LICENSE`](LICENSE). The license covers the scripts, analysis code, documentation and result files written by the team. It does not cover the third-party benchmark, data or model weights listed below, which keep their own licenses.

### Third-party code, data and models

- **τ²-bench / τ³** (code and airline, retail and telecom data), Sierra Research: [github.com/sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench). It is downloaded by `scripts/bootstrap.sh`, is not redistributed here and is used under its own license. Policy and tool-schema files copied into the RQ branches (for example `tau_policy.md` and `airline_replay.json`) come from this benchmark and keep its license.
- **Models** (weights downloaded from Hugging Face, not redistributed): Qwen3-4B, 8B, 14B and 32B and Qwen3.6-27B (Qwen team, Alibaba), gpt-oss-20b and gpt-oss-120b (OpenAI), Llama-3.1-Nemotron-Nano-8B-v1 (NVIDIA), Phi-4-reasoning (Microsoft) and Llama-4-Scout-17B (Meta). Each model is used under the license on its model card.

## Copyright

© 2026 Venkatesh Mishra, Amrit Kandasamy, Ishita Ranjan, Manav, Prem Pagare, Punarva Bettadamane Channabasappa, Raveena Phadnis  
Developed as a course project for **CSE 576: Topics in NLP, Fall 2026**, at **Arizona State University**.  
Course instructor: **Dr. Vivek Gupta**.
