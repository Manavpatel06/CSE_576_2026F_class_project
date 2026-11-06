"""Compare one 14B RQ3 scorer input with Manav's published full-sequence rows."""
import argparse
import csv
import io
import json
import subprocess
from pathlib import Path

from .from_rq2 import sanitize
from .hf import create_rq2_full_backend

SOURCE = "8731f268d86a39e27b6730bab902139bf041223c"
REVISION = "40c069824f4251a91eefaf281ebe4c544efd3e18"
POINT = "t1_a0"
BASE = "reports/rq2_tau/"


def blob(path):
    return subprocess.check_output(["git", "show", f"{SOURCE}:{BASE}{path}"]).decode("utf-8")


def one(rows, predicate):
    matches = [row for row in rows if predicate(row)]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching reference row, found {len(matches)}")
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    point = one(map(json.loads, blob("inputs/tau_decision_points.jsonl").splitlines()),
                lambda row: row["id"] == POINT)
    trace = one(map(json.loads, blob("tau_traces.jsonl").splitlines()),
                lambda row: row["id"] == POINT and row["ok"])
    tools = json.loads(blob("inputs/tau_tools.json"))
    names = [tool["function"]["name"] for tool in tools]
    if len(names) != 14 or len(set(names)) != 14 or point["gold"] != trace["gold"]:
        raise ValueError("Unexpected tool set or gold label")
    csv_rows = list(csv.DictReader(io.StringIO(blob("fullscore/unmask_14B_full.csv"))))
    expected = {
        "no_trace": one(csv_rows, lambda r: r["id"] == POINT and r["order"] == "no_trace"),
        "full_trace": one(csv_rows, lambda r: r["id"] == POINT and r["order"] == "backward"
                          and r["k"] == r["n"]),
    }
    backend = create_rq2_full_backend("Qwen/Qwen3-14B", REVISION)
    if backend.metadata["resolved_revision"] != REVISION:
        raise ValueError("Loaded model revision does not match reference")
    prefix = backend.tokenizer.apply_chat_template(
        [{"role": "system", "content": blob("inputs/tau_policy.md")}] + point["messages"],
        tools=tools, tokenize=False, add_generation_prompt=True, enable_thinking=True)
    candidates = [backend.encode(name + '"') for name in names]
    checks = {}
    for condition, text in [("no_trace", ""), ("full_trace", sanitize(trace["trace"], names))]:
        # Re-tokenize the complete prompt to match RQ2's reference conditions.
        ids = backend.encode(prefix + '<think>\n' + text + '\n</think>\n\n<tool_call>\n{"name": "')
        scores = backend.score_tokens(ids, candidates)
        probabilities = backend.torch.log_softmax(backend.torch.tensor(scores), 0).exp()
        gold_prob = probabilities[names.index(point["gold"])].item()
        top = names[probabilities.argmax().item()]
        ref = expected[condition]
        error = abs(gold_prob - float(ref["p_gold"]))
        checks[condition] = dict(observed=gold_prob, reference=float(ref["p_gold"]),
            absolute_error=error, top_tool=top, reference_top_tool=ref["argmax"],
            prompt_tokens=len(ids), reference_prompt_tokens=int(ref["n_tok"]),
            passed=(error <= 5.1e-6 and top == ref["argmax"] and len(ids) == int(ref["n_tok"])))
    passed = all(row["passed"] for row in checks.values())
    report = dict(source=SOURCE, point=POINT, backend=backend.metadata, checks=checks,
                  tolerance=5.1e-6, passed=passed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2))
    if not passed:
        raise SystemExit("Reference mismatch; inspect the saved checks")
    print("RQ3_RQ2_REFERENCE_PASSED")


if __name__ == "__main__":
    main()
