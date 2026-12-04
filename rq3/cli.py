"""CLI: python -m rq3.cli --help. Offline commands do not import torch."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import statistics

from .core import (SCHEMA, TOOL_PREFIX, budget, compress, digest, metrics, normalize,
                   read_jsonl, replay_ids, validate_snapshot, write_jsonl)


def snapshots(path):
    rows = [validate_snapshot(s) for s in read_jsonl(path)]
    if not rows or len({s["snapshot_id"] for s in rows}) != len(rows):
        raise ValueError("Need nonempty snapshots with unique snapshot_id values")
    return rows


def load_labels(path, known):
    labels = {}
    if path:
        for row in read_jsonl(path):
            key = row["snapshot_id"]
            if key not in known or key in labels:
                raise ValueError(f"Unknown/duplicate label ID: {key}")
            acceptable = row.get("acceptable_tools")
            if acceptable is None:
                continue
            if not row.get("reviewed_by", "").strip() or not row.get("rationale", "").strip():
                raise ValueError(f"Reviewed labels need reviewed_by and rationale: {key}")
            tools = known[key]["candidate_tools"]
            if not isinstance(acceptable, list) or not acceptable or len(set(acceptable)) != len(acceptable) or not set(acceptable) <= set(tools):
                raise ValueError(f"Invalid acceptable tool set for {key}")
            labels[key] = acceptable
    return labels


def evaluate(rows, backend, ratios, seeds, length_controls, labels=None, external=None, population=None, methods=None):
    labels, external = labels or {}, external or {}
    population = population or digest([s["snapshot_id"] for s in rows])
    for s in rows:
        if backend.metadata["model"] != s["model"] or backend.metadata["tokenizer_fingerprint"] != s["tokenizer_fingerprint"]:
            raise ValueError("Model/tokenizer differs from snapshot; collect and score with the same model")
        if backend.metadata.get("resolved_revision") != s.get("resolved_revision"):
            raise ValueError("Model revision differs from snapshot")
        tools = s["candidate_tools"]
        def score(ids, control="natural", filler_id=None):
            prompt = replay_ids(s, ids, control, filler_id)
            if s.get("candidate_token_ids") is not None:
                if not hasattr(backend, "score_tokens"):
                    raise ValueError("Shared replay backend must expose score_tokens(prompt_ids, candidate_token_ids)")
                return normalize(backend.score_tokens(prompt, s["candidate_token_ids"]))
            return normalize(backend.score(prompt, tools))

        p0 = score(s["trace_ids"])
        baseline_verification = "not_available"
        if s.get("source_baseline_logp") is not None:
            source = s["source_baseline_logp"]
            if len(source) != len(tools) or not all(math.isfinite(v) for v in source):
                raise ValueError("Invalid source baseline distribution")
            if abs(math.fsum(math.exp(x) for x in source) - 1) > 1e-5:
                raise ValueError("Source baseline must contain normalized candidate log probabilities")
            error = max(abs(a-b) for a,b in zip(p0, source))
            tolerance = getattr(backend, "baseline_atol", 1e-4)
            if error > tolerance:
                raise ValueError(f"Shared baseline verification failed ({error:.6g} > {tolerance}); check scorer, precision, serialization and model revision")
            baseline_verification = "passed_against_source"
        variants = [("original", 1.0, None, s["trace_ids"], None), ("no_trace", 0.0, None, [], None)]
        for ratio in ratios:
            variants.append(("truncate", ratio, None, compress(s["trace_ids"], "truncate", ratio), None))
            variants.append(("truncate_end", ratio, None, compress(s["trace_ids"], "truncate_end", ratio), None))
            for seed in seeds:
                derived = int(digest([s["snapshot_id"], seed])[:16], 16)
                variants.append(("random", ratio, seed, compress(s["trace_ids"], "random", ratio, derived), None))
            for method in ("summary", "tokenskip"):
                ext = external.get((s["snapshot_id"], method, ratio))
                if ext is not None:
                    ids = backend.encode(ext["text"])
                    if not 0 < len(ids) <= budget(len(s["trace_ids"]), ratio):
                        raise ValueError(f"{method} violates token budget: {s['snapshot_id']}, {ratio}")
                    # Compare deletion controls at exactly the imported output length.
                    variants.append((method, ratio, None, ids, ext["provenance"]))
                    variants.append((f"truncate_matched_{method}", ratio, None, s["trace_ids"][:len(ids)], None))
                    variants.append((f"truncate_end_matched_{method}", ratio, None, s["trace_ids"][-len(ids):], None))
                    for seed in seeds:
                        import random
                        rng = random.Random(int(digest([s["snapshot_id"], seed])[:16], 16))
                        selected = sorted(rng.sample(range(len(s["trace_ids"])), len(ids)))
                        variants.append((f"random_matched_{method}", ratio, seed, [s["trace_ids"][i] for i in selected], None))
        filler = backend.encode(".")
        if len(filler) != 1:
            raise ValueError("Expected a one-token filler")
        for control in length_controls:
            for method, ratio, seed, ids, provenance in variants:
                if methods is not None and method not in methods:
                    continue
                logp = p0 if method == "original" else score(ids, control, filler[0])
                m = metrics(tools, p0, logp, labels.get(s["snapshot_id"]))
                gold_index = tools.index(s["gold_tool"]) if s.get("gold_tool") else None
                yield {
                    "schema": "rq3.result.v1", "snapshot_id": s["snapshot_id"],
                    "snapshot_sha256": digest(s), "task_id": s["task_id"], "domain": s["domain"],
                    "population_sha256": population,
                    "trial": s.get("trial"), "method": method, "target_ratio": ratio,
                    "seed": seed, "length_control": control, "original_tokens": len(s["trace_ids"]),
                    "retained_tokens": len(ids), "actual_ratio": len(ids) / len(s["trace_ids"]),
                    "prompt_tokens": len(replay_ids(s, ids, control, filler[0])),
                    "candidate_tools": tools, "candidate_logp": logp,
                    "candidate_set_sha256": digest(tools), "acceptable_tools": labels.get(s["snapshot_id"]),
                    "top_tool_preserved": m["baseline_top_tool"] == m["compressed_top_tool"],
                    "observed_tool_agreement": m["compressed_top_tool"] == s["reference_tool"] if s.get("reference_tool") else None,
                    "gold_tool": s.get("gold_tool"),
                    "p_gold0": math.exp(p0[gold_index]) if gold_index is not None else None,
                    "p_gold_compressed": math.exp(logp[gold_index]) if gold_index is not None else None,
                    "delta_p_gold": math.exp(p0[gold_index])-math.exp(logp[gold_index]) if gold_index is not None else None,
                    "gold_tool_accuracy": m["compressed_top_tool"] == s["gold_tool"] if gold_index is not None else None,
                    "score_scope": s.get("score_scope", "tool_name_conditional_on_forced_tool_header"),
                    "snapshot_origin": s.get("snapshot_origin", "standalone_generated"),
                    "source_provenance": s.get("source_provenance"),
                    "trace_preprocessing": s.get("trace_preprocessing"),
                    "baseline_verification": baseline_verification,
                    "filler_token_id": filler[0] if control == "padded" else None,
                    "data_kind": s.get("data_kind", "benchmark"),
                    "backend": backend.metadata, "external_provenance": provenance,
                    "trace_sha256": digest(ids), **m,
                }


def load_external(path, known, ratios):
    result = {}
    if path:
        for row in read_jsonl(path):
            key = (row["snapshot_id"], row["method"], float(row["ratio"]))
            if key[0] not in known or key[1] not in ("summary", "tokenskip") or key[2] not in ratios or key in result:
                raise ValueError(f"Unknown/duplicate external trace: {key}")
            if not isinstance(row.get("text"), str) or not row["text"].strip():
                raise ValueError(f"Empty external trace: {key}")
            if row.get("snapshot_sha256") != digest(known[key[0]]):
                raise ValueError(f"External trace was not produced from this exact snapshot: {key}")
            provenance = row.get("provenance")
            if not isinstance(provenance, dict) or not provenance.get("procedure") or not provenance.get("model"):
                raise ValueError(f"External trace needs model/procedure provenance: {key}")
            if key[1] == "tokenskip" and not provenance.get("checkpoint"):
                raise ValueError("TokenSkip requires a real checkpoint and procedure; random deletion is not TokenSkip")
            result[key] = row
    return result


def aggregate(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["data_kind"], row["domain"], row.get("snapshot_origin","standalone_generated"), row["length_control"], row["method"], row["target_ratio"])].append(row)
    output = []
    fields = ("actual_ratio", "q0", "q_compressed", "delta_q", "p_gold0", "p_gold_compressed", "delta_p_gold", "gold_tool_accuracy", "kl_nats", "top_tool_preserved", "observed_tool_agreement")
    for key, members in sorted(groups.items()):
        tasks = defaultdict(list)
        for row in members:
            tasks[row["task_id"]].append(row)
        record = dict(zip(("data_kind", "domain", "snapshot_origin", "length_control", "method", "target_ratio"), key))
        record.update(tasks=len(tasks), snapshots=len({x["snapshot_id"] for x in members}),
                      observations=len(members), labeled_snapshots=len({x["snapshot_id"] for x in members if x["q0"] is not None}))
        # First average seeds within a snapshot, then snapshots within a task,
        # then tasks. A long trajectory must not get disproportionate weight.
        for field in fields:
            task_means = []
            for task_rows in tasks.values():
                by_snapshot = defaultdict(list)
                for row in task_rows:
                    if row.get(field) is not None:
                        by_snapshot[row["snapshot_id"]].append(float(row[field]))
                if by_snapshot:
                    task_means.append(statistics.mean(statistics.mean(v) for v in by_snapshot.values()))
            record["mean_" + field] = statistics.mean(task_means) if task_means else None
        output.append(record)
    return output


def report(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = list(read_jsonl(args.results))
    if not rows:
        raise ValueError("Results are empty")
    if len({digest(x["backend"]) for x in rows}) != 1:
        raise ValueError("Do not aggregate different model configurations")
    contracts = {(x.get("score_scope"), digest(x.get("trace_preprocessing")), x.get("population_sha256")) for x in rows}
    if len(contracts) != 1:
        raise ValueError("Do not mix different score definitions, trace preprocessing, or evaluation populations")
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    summary = aggregate(rows)
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    panels = sorted({(x["data_kind"], x["domain"], x["snapshot_origin"], x["length_control"]) for x in summary})
    for kind, domain, origin, control in panels:
        subset = [x for x in summary if (x["data_kind"], x["domain"], x["snapshot_origin"], x["length_control"]) == (kind, domain, origin, control)]
        fig, axes = plt.subplots(1, 4, figsize=(16, 3.8))
        for ax, field, title in zip(axes, ("p_gold_compressed", "q_compressed", "kl_nats", "top_tool_preserved"),
                                    ("Gold-next-tool probability", "Acceptable-tool probability (reviewed)", "Distribution shift (KL, nats)", "Baseline top-tool agreement")):
            for method in sorted({x["method"] for x in subset}):
                points = sorted([x for x in subset if x["method"] == method and x["mean_" + field] is not None], key=lambda x:x["mean_actual_ratio"])
                if points:
                    ax.plot([x["mean_actual_ratio"] for x in points], [x["mean_" + field] for x in points], marker="o", label=method)
            ax.set(title=title, xlabel="Fraction of trace tokens retained", xlim=(-0.03, 1.03))
            if field != "kl_nats":
                ax.set_ylim(-0.03, 1.03)
            ax.grid(alpha=.2)
            if ax.lines:
                ax.legend(fontsize=6)
            else:
                ax.text(.5, .5, "Gold tool required" if field == "p_gold_compressed" else "Reviewed labels required", ha="center", transform=ax.transAxes)
        fig.suptitle(f"{'SYNTHETIC DEMO — ' if kind != 'benchmark' else ''}{domain} / {origin} / {control}; task-balanced means")
        fig.tight_layout()
        fig.savefig(out / f"{kind}-{domain}-{origin}-{control}.png", dpi=180)
        plt.close(fig)
    print(f"Wrote {out / 'summary.csv'} and {len(panels)} graph(s)")


def make_summaries(args):
    from transformers import AutoTokenizer
    from .hf import HFBackend, tokenizer_fingerprint
    rows = snapshots(args.snapshots)
    if any(s["model"] == args.model for s in rows):
        raise ValueError("Use a different summarizer model to separate compressor and evaluated agent")
    backend = HFBackend(args.model, args.revision)
    tokenizers = {}
    output = []
    for s in rows:
        key = (s["model"], s.get("resolved_revision"))
        if key not in tokenizers:
            tokenizers[key] = AutoTokenizer.from_pretrained(key[0], revision=key[1])
        target = tokenizers[key]
        if tokenizer_fingerprint(target) != s["tokenizer_fingerprint"]:
            raise ValueError("Target tokenizer differs from snapshot")
        trace = target.decode(s["trace_ids"], skip_special_tokens=False)
        for ratio in args.ratios:
            limit = budget(len(s["trace_ids"]), ratio)
            text = None
            for attempt in range(3):
                requested = max(1, int(limit * (0.75 ** attempt)))
                message = f"Compress the reasoning below into at most {requested} target-model tokens. Keep remaining identifiers, policy conditions, and decision-relevant meaning. Add no facts, explicit tool names, or argument values that are absent from the input. Return only the compressed reasoning.\n\n{trace}"
                prompt = backend.tokenizer.apply_chat_template([{"role":"user", "content":message}], tokenize=True, add_generation_prompt=True, enable_thinking=False)
                generated = backend.generate(prompt, seed=args.seed, max_new_tokens=max(64, limit * 2), temperature=0)
                candidate = backend.tokenizer.decode(generated, skip_special_tokens=True).strip()
                if 0 < len(target.encode(candidate, add_special_tokens=False)) <= limit:
                    text = candidate
                    break
            if text is None:
                raise ValueError(f"Summarizer did not meet budget for {s['snapshot_id']}, {ratio}; no truncation silently applied")
            output.append({"snapshot_id":s["snapshot_id"], "snapshot_sha256":digest(s), "method":"summary", "ratio":ratio, "text":text,
                           "provenance":{"model":args.model, "revision":backend.metadata["resolved_revision"],
                                         "procedure":"separate-model summary; up to 3 budget retries; semantic fidelity requires review", "seed":args.seed}})
    write_jsonl(args.output, output)
    print(f"Wrote {len(output)} summaries; review fidelity before evaluation")


def stratify(args):
    if args.min_trials < 1 or not 0 <= args.mostly_fail_below < args.mostly_pass_above <= 1:
        raise ValueError("Invalid minimum trial count or task grouping cutoffs")
    by_task = defaultdict(dict)
    for row in read_jsonl(args.trials):
        key = (row["domain"], row["task_id"])
        trial = row["trial"]
        if trial in by_task[key]:
            raise ValueError(f"Duplicate trial {key}/{trial}")
        reward = row.get("reward")
        if reward not in (0, 1):
            raise ValueError("Use completed binary-reward runs; errors/missing runs must be retried")
        by_task[key][trial] = reward
    output = []
    for (domain, task), trials in sorted(by_task.items()):
        n, successes = len(trials), sum(trials.values())
        rate = successes / n
        group = "insufficient_trials" if n < args.min_trials else "mostly_wrong" if rate < args.mostly_fail_below else "mostly_right" if rate > args.mostly_pass_above else "mixed"
        output.append({"domain":domain, "task_id":task, "trials":n, "successes":successes, "pass_rate":rate, "group":group,
                       "min_trials":args.min_trials, "mostly_fail_below":args.mostly_fail_below, "mostly_pass_above":args.mostly_pass_above})
    write_jsonl(args.output, output)
    print(f"Wrote {len(output)} task classifications; strict <{args.mostly_fail_below}/>{args.mostly_pass_above} cutoffs, minimum {args.min_trials} trials")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "label-template", "evaluate", "summarize"):
        p = sub.add_parser(name)
        p.add_argument("--snapshots", required=True)
        if name != "validate":
            p.add_argument("--output", required=True)
        if name in ("evaluate", "summarize"):
            p.add_argument("--model", default="Qwen/Qwen3-14B" if name == "evaluate" else "Qwen/Qwen3-0.6B")
            p.add_argument("--revision")
            p.add_argument("--ratios", type=float, nargs="+", default=[.5,.25])
        if name == "evaluate":
            p.add_argument("--backend", default="hf", help="hf, or trusted Python module:factory exposing score_tokens")
            p.add_argument("--baseline-atol", type=float, default=1e-4)
            p.add_argument("--limit", type=int, help="Smoke test only: evaluate first N shared snapshots, without recollecting trajectories")
            p.add_argument("--labels")
            p.add_argument("--external")
            p.add_argument("--seeds", type=int, nargs="+", default=[11,22,33,44,55])
            p.add_argument("--length-controls", choices=["natural","padded"], nargs="+", default=["natural","padded"])
        if name == "summarize":
            p.add_argument("--seed", type=int, default=11)
    p = sub.add_parser("report")
    p.add_argument("--results", required=True)
    p.add_argument("--output", required=True)
    p = sub.add_parser("stratify")
    p.add_argument("--trials", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--min-trials", type=int, default=4)
    p.add_argument("--mostly-fail-below", type=float, default=.25)
    p.add_argument("--mostly-pass-above", type=float, default=.75)
    from .shared import add_commands, run_command
    add_commands(sub)
    args = parser.parse_args()
    if args.command in ("inspect-shared", "import-shared"):
        return run_command(args)
    if args.command == "report":
        return report(args)
    if args.command == "stratify":
        return stratify(args)
    rows = snapshots(args.snapshots)
    known = {s["snapshot_id"]:s for s in rows}
    if args.command == "validate":
        print(f"Validated {len(rows)} snapshots from {len({s['task_id'] for s in rows})} tasks")
    elif args.command == "label-template":
        write_jsonl(args.output, ({"snapshot_id":s["snapshot_id"], "acceptable_tools":None, "reviewed_by":"", "rationale":""} for s in rows))
    elif args.command == "summarize":
        make_summaries(args)
    else:
        if len(set(args.ratios)) != len(args.ratios) or any(not 0 < r < 1 for r in args.ratios):
            raise ValueError("Compression ratios must be unique and in (0, 1)")
        if len(set(args.seeds)) != len(args.seeds) or len(set(args.length_controls)) != len(args.length_controls):
            raise ValueError("Duplicate seeds or length controls")
        labels = load_labels(args.labels, known)
        external = load_external(args.external, known, args.ratios)
        if args.limit is not None:
            if args.limit < 1:
                raise ValueError("--limit must be positive")
            rows = rows[:args.limit]
        if not math.isfinite(args.baseline_atol) or args.baseline_atol <= 0:
            raise ValueError("Baseline comparison tolerance must be positive and finite")
        from .shared import make_backend
        backend = make_backend(args, rows)
        write_jsonl(args.output, evaluate(rows, backend, args.ratios, args.seeds, args.length_controls, labels, external))
        print(f"Wrote {args.output}; {len(labels)}/{len(rows)} snapshots have reviewed labels")


if __name__ == "__main__":
    main()
