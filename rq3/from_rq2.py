"""Prepare exact full-prompt token snapshots from Manav's actual RQ2 export format.

No trace generation or simulator is needed. Run with the target tokenizer on Sol.
This reproduces the inspected d059085 RQ2 prompt/sanitization/choice construction.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from .core import SCHEMA, read_jsonl, validate_snapshot, write_jsonl


def sanitize(trace, names):
    # Source: scripts/rq2_tau/rq2_unmask.py on origin/Manav d059085.
    # Tool names are replaced. Arguments/identifiers are NOT stripped here.
    for name in sorted(names, key=len, reverse=True):
        for variant in {name, name.replace("_", " "), name.replace("_", "-")}:
            trace = re.sub(re.escape(variant), "[TOOL]", trace, flags=re.I)
    trace = re.sub(r"`\[TOOL\]`", "[TOOL]", trace)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", trace) if s.strip()]
    return " ".join(sentences)


def prepare(points, traces, tools, policy, tokenizer, metadata):
    names = [t["function"]["name"] for t in tools]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate tool names")
    by_id = {p["id"]:p for p in points}
    if len(by_id) != len(points):
        raise ValueError("Duplicate decision-point IDs")
    seen = set()
    for tr in traces:
        if not tr.get("ok"):
            continue
        if tr["id"] in seen:
            raise ValueError("Duplicate trace ID")
        seen.add(tr["id"])
        if tr["id"] not in by_id:
            raise ValueError(f"Missing decision-point context: {tr['id']}")
        pt = by_id[tr["id"]]
        if pt["gold"] != tr["gold"] or tr.get("pred") != tr["gold"]:
            raise ValueError("Trace/gold/decision-point mismatch")
        text = sanitize(tr["trace"], names)
        if not text:
            raise ValueError("Empty sanitized trace")
        prompt = tokenizer.apply_chat_template(
            [{"role":"system", "content":policy}] + pt["messages"], tools=tools,
            tokenize=False, add_generation_prompt=True, enable_thinking=True)
        before = prompt + "<think>\n"
        after = '\n</think>\n\n<tool_call>\n{"name": "'
        full = before + text + after
        encoded = tokenizer(full, add_special_tokens=False, return_offsets_mapping=True)
        ids, offsets = encoded["input_ids"], encoded["offset_mapping"]
        start, end = len(before), len(before) + len(text)
        hits = [i for i,(a,b) in enumerate(offsets) if b>a and b>start and a<end]
        if not hits:
            raise ValueError("Tokenizer did not identify a nonempty trace span")
        lo, hi = min(hits), max(hits)+1
        s = {"schema":SCHEMA, **metadata, "snapshot_id":str(pt["id"]),
             "task_id":str(pt["task_id"]), "domain":"airline", "gold_tool":tr["gold"],
             "reference_tool":tr["pred"], "prefix_ids":ids[:lo], "trace_ids":ids[lo:hi], "suffix_ids":ids[hi:],
             "trace_text":tokenizer.decode(ids[lo:hi],skip_special_tokens=False),
             "sanitized_trace_text":text, "candidate_tools":names,
             "candidate_token_ids":[tokenizer.encode(n+'"',add_special_tokens=False) for n in names],
             "snapshot_origin":"manav_rq2_replay", "data_kind":"benchmark",
             "score_scope":"rq2_native_tool_header_tool_name_plus_quote",
             "trace_preprocessing":{"tool_names_stripped":True,"arguments_stripped":False,
                 "procedure":"RQ2 strip_tool_names; split_sents; join with single spaces"},
             "population_selection":"RQ2 uncertain-without-trace points whose saved generated action was gold (ok=true)",
             "span_definition":"tokens overlapping sanitized trace characters; boundary whitespace may share a token",
             "original_prompt_token_identity_verified":ids == ids[:lo]+ids[lo:hi]+ids[hi:],
             "source_historical_model_revision":"not recorded in committed RQ2 outputs"}
        # One full original prompt encoding is split; independent encodings at
        # text boundaries could change BPE merges and fail baseline equivalence.
        assert s["prefix_ids"]+s["trace_ids"]+s["suffix_ids"] == tokenizer.encode(full,add_special_tokens=False)
        yield validate_snapshot(s)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("points","traces","tools","policy","source-scorer","output"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--model",default="Qwen/Qwen3-14B")
    p.add_argument("--revision",required=True,help="Exact 40-hex HF model/tokenizer revision used for this run")
    p.add_argument("--source-commit",required=True)
    args=p.parse_args()
    required=[Path(getattr(args,n)) for n in ("points","traces","tools","policy","source_scorer")]
    missing=[str(path) for path in required if not path.is_file()]
    if missing:
        p.error("Missing required input(s): "+", ".join(missing))
    if not all(re.fullmatch("[0-9a-f]{40}",value) for value in (args.revision,args.source_commit)):
        p.error("Model revision and source commit must be exact lowercase 40-hex commits")
    from transformers import AutoTokenizer
    from .hf import tokenizer_fingerprint
    tok=AutoTokenizer.from_pretrained(args.model,revision=args.revision,use_fast=True)
    provenance={"repository":"https://github.com/VenkyMishra/CSE_576_2026F_class_project",
                "branch":"Manav","commit":args.source_commit,
                "input_sha256":{path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in required}}
    metadata={"model":args.model,"resolved_revision":args.revision,
              "tokenizer_fingerprint":tokenizer_fingerprint(tok),"source_provenance":provenance}
    rows=list(prepare(list(read_jsonl(args.points)),list(read_jsonl(args.traces)),
                      json.loads(Path(args.tools).read_text(encoding="utf-8")),
                      Path(args.policy).read_text(encoding="utf-8"),tok,metadata))
    if not rows:
        p.error("No eligible traces joined")
    write_jsonl(args.output,rows)
    print(f"Prepared {len(rows)} RQ2-selected snapshots; zero model inference calls. Historical GPU parity still requires validation.")


if __name__=="__main__":
    main()
