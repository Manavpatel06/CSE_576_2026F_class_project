"""Explicit shared-data import contract and trusted scorer adapter interface.

This is not a reverse-engineered adapter for Prem's unavailable source format.
Map actual upstream fields and pass original token IDs and candidate sequences.
"""
import hashlib
import importlib
import json
import math
from pathlib import Path
import re

from .core import SCHEMA, digest, read_jsonl, validate_snapshot, write_jsonl


def field(row, path):
    current = row
    for key in path.split("."):
        current = current[int(key)] if isinstance(current, list) else current[key]
    return current


def source_rows(path, format="jsonl", records_path=None):
    if format == "jsonl":
        if records_path:
            raise ValueError("--records-path is only valid for JSON files")
        return list(read_jsonl(path))
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if records_path:
        value = field(value, records_path)
    if not isinstance(value, list):
        raise ValueError("JSON must contain a record array; specify --records-path if nested")
    return value


def describe(value):
    if isinstance(value, dict):
        return {key:describe(v) for key,v in value.items()}
    if isinstance(value, list):
        return {"type":"list", "length":len(value), "first_type":type(value[0]).__name__ if value else None,
                "first_structure":describe(value[0]) if value and isinstance(value[0],(dict,list)) else None}
    return {"type":type(value).__name__}  # No private conversation contents.


def convert(rows, manifest, source_hash):
    if manifest.get("schema") != "rq3.shared-import.v1":
        raise ValueError("Unsupported shared-import manifest")
    for key in ("source_repository", "source_branch", "score_scope", "model"):
        if not isinstance(manifest.get(key), str) or not manifest[key] or "REPLACE" in manifest[key]:
            raise ValueError(f"Manifest needs actual {key}")
    for key, size in (("source_commit",40),("resolved_revision",40),("tokenizer_fingerprint",64)):
        if not re.fullmatch(f"[0-9a-f]{{{size}}}",manifest.get(key,"")):
            raise ValueError(f"Manifest needs actual {key} ({size} lowercase hex characters)")
    cleaning = manifest.get("trace_preprocessing",{})
    if cleaning.get("tool_names_stripped") is not True or cleaning.get("arguments_stripped") is not True or not cleaning.get("procedure") or "REPLACE" in cleaning["procedure"]:
        raise ValueError("Document the actual upstream trace preprocessing; no sanitization is invented here")
    mapping = manifest.get("field_map",{})
    required = ("snapshot_id", "task_id", "prefix_ids", "trace_ids", "suffix_ids", "candidate_tools", "candidate_token_ids", "gold_tool")
    if not all(isinstance(mapping.get(key),str) and mapping[key] for key in required):
        raise ValueError("Map all required shared fields, including exact candidate token sequences")
    ids = set()
    for row in rows:
        s = {key:field(row,mapping[key]) for key in required}
        s["snapshot_id"], s["task_id"] = str(s["snapshot_id"]), str(s["task_id"])
        if s["snapshot_id"] in ids:
            raise ValueError(f"Duplicate snapshot ID: {s['snapshot_id']}")
        ids.add(s["snapshot_id"])
        for key in ("reference_tool", "trial", "turn", "trace_text", "source_baseline_logp"):
            if mapping.get(key):
                s[key] = field(row,mapping[key])
        if len(s["candidate_tools"]) != manifest.get("expected_tool_count",14):
            raise ValueError("Candidate tool count differs from manifest")
        s.update({"schema":SCHEMA, "domain":manifest.get("domain","airline"),
                  "model":manifest["model"], "resolved_revision":manifest["resolved_revision"],
                  "tokenizer_fingerprint":manifest["tokenizer_fingerprint"],
                  "snapshot_origin":"shared_gold_replay", "data_kind":"benchmark",
                  "score_scope":manifest["score_scope"], "trace_preprocessing":cleaning,
                  "source_provenance":{"repository":manifest["source_repository"], "branch":manifest["source_branch"],
                                       "commit":manifest["source_commit"], "file_sha256":source_hash,
                                       "source_record_sha256":digest(row), "manifest_sha256":digest(manifest)},
                  "preprocessing_verification":"upstream declaration; independently review upstream code/trace export"})
        if s.get("source_baseline_logp") is not None:
            logp = s["source_baseline_logp"]
            if len(logp)!=len(s["candidate_tools"]) or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in logp) or abs(sum(math.exp(x) for x in logp)-1)>1e-5:
                raise ValueError("Mapped source_baseline_logp must be normalized log probabilities in candidate order")
        # Do not turn a single gold-next-tool reference into an acceptable-action set.
        yield validate_snapshot(s)


def add_commands(sub):
    for name in ("inspect-shared", "import-shared"):
        p = sub.add_parser(name, help="Inspect/map actual shared exports without assuming their schema")
        p.add_argument("--input", required=True)
        p.add_argument("--format", choices=["jsonl","json"], default="jsonl")
        p.add_argument("--records-path")
        if name == "import-shared":
            p.add_argument("--manifest", required=True)
            p.add_argument("--output", required=True)


def run_command(args):
    rows = source_rows(args.input,args.format,args.records_path)
    if not rows:
        raise ValueError("Shared file contains no records")
    if args.command == "inspect-shared":
        print(json.dumps({"records":len(rows),"first_record_structure":describe(rows[0])},indent=2))
    else:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        sha = hashlib.sha256(Path(args.input).read_bytes()).hexdigest()
        converted = list(convert(rows,manifest,sha))
        write_jsonl(args.output,converted)
        print(f"Imported {len(converted)} shared snapshots; {len({s['task_id'] for s in converted})} tasks. No model calls, simulator calls, or automatic labels.")


def make_backend(args, rows):
    revision = args.revision or rows[0].get("resolved_revision")
    if args.backend == "hf":
        from .hf import HFBackend
        backend = HFBackend(args.model,revision)
    else:
        module, separator, factory = args.backend.partition(":")
        if not separator or not module or not factory:
            raise ValueError("--backend must be hf or module:factory from trusted team code")
        backend = getattr(importlib.import_module(module),factory)(model=args.model,revision=revision)
        for method in ("score_tokens","encode","decode"):
            if not callable(getattr(backend,method,None)):
                raise ValueError(f"Shared scorer adapter needs {method}")
        if not isinstance(getattr(backend,"metadata",None),dict) or not backend.metadata.get("scorer_id"):
            raise ValueError("Shared scorer adapter must identify its scorer_id and model/tokenizer provenance")
    backend.baseline_atol = args.baseline_atol
    return backend
