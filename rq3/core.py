"""Dependency-free data validation, interventions and candidate-set metrics."""
import hashlib
import json
import math
import os
import random
from pathlib import Path
import uuid

SCHEMA = "rq3.snapshot.v1"
TOOL_PREFIX = '\n\n<tool_call>\n{"name": '


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{path}:{n}: invalid JSON") from exc


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # A failed scorer/import must never leave a plausible-looking partial result.
    # Cooperating writers use an exclusive lock; rename works on Windows and Sol.
    staging = path.with_name(f".{path.name}.{uuid.uuid4().hex}.partial")
    lock = path.with_name(f".{path.name}.lock")
    with lock.open("x", encoding="utf-8"):
        pass
    try:
        if path.exists():
            raise FileExistsError(path)
        with staging.open("x", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        if path.exists():
            raise FileExistsError(path)
        os.rename(staging, path)
    finally:
        staging.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def validate_snapshot(s):
    if s.get("schema") != SCHEMA:
        raise ValueError("Unsupported snapshot schema")
    for field in ("snapshot_id", "task_id", "domain", "model", "tokenizer_fingerprint"):
        if not isinstance(s.get(field), str) or not s[field]:
            raise ValueError(f"Missing {field}")
    for field in ("prefix_ids", "trace_ids", "suffix_ids"):
        ids = s.get(field)
        if not isinstance(ids, list) or not ids or any(type(i) is not int or i < 0 for i in ids):
            raise ValueError(f"{field} must be a nonempty token-ID list")
    tools = s.get("candidate_tools")
    if not isinstance(tools, list) or len(tools) < 2 or any(not isinstance(x, str) or not x for x in tools):
        raise ValueError("At least two candidate tools are required")
    if len(set(tools)) != len(tools) or (s.get("reference_tool") is not None and s["reference_tool"] not in tools):
        raise ValueError("Duplicate tools or invalid observed reference tool")
    if s.get("gold_tool") is not None and s["gold_tool"] not in tools:
        raise ValueError("Gold tool is not a candidate")
    candidates = s.get("candidate_token_ids")
    if candidates is not None:
        if not isinstance(candidates, list) or len(candidates) != len(tools):
            raise ValueError("One candidate token sequence per tool is required")
        for ids in candidates:
            if not isinstance(ids, list) or not ids or any(type(i) is not int or i < 0 for i in ids):
                raise ValueError("Invalid candidate token sequence")
        for i, a in enumerate(candidates):
            for j, b in enumerate(candidates):
                if i != j and a == b[:len(a)]:
                    raise ValueError("Candidate token sequences must be unique and prefix-free")
    if s.get("snapshot_origin") == "shared_gold_replay":
        if candidates is None or not s.get("source_provenance"):
            raise ValueError("Shared snapshots need exact candidate IDs and source provenance")
        if not s.get("trace_preprocessing", {}).get("tool_names_stripped") or not s.get("trace_preprocessing", {}).get("arguments_stripped"):
            raise ValueError("Shared replay requires declared upstream tool-name/argument stripping")
    return s


def normalize(scores):
    if len(scores) < 2 or not all(math.isfinite(x) for x in scores):
        raise ValueError("Need finite scores for at least two candidates")
    peak = max(scores)
    log_z = peak + math.log(math.fsum(math.exp(x - peak) for x in scores))
    return [x - log_z for x in scores]


def metrics(tools, baseline_logp, edited_logp, acceptable=None):
    if len(tools) != len(baseline_logp) or len(tools) != len(edited_logp):
        raise ValueError("Candidate set mismatch")
    if acceptable is not None and (not acceptable or not set(acceptable) <= set(tools)):
        raise ValueError("Acceptable tools must be a nonempty subset of the candidate set")
    p0, pt = [math.exp(x) for x in baseline_logp], [math.exp(x) for x in edited_logp]
    q0 = math.fsum(p for t, p in zip(tools, p0) if t in acceptable) if acceptable is not None else None
    qt = math.fsum(p for t, p in zip(tools, pt) if t in acceptable) if acceptable is not None else None
    return {
        "q0": q0, "q_compressed": qt, "delta_q": q0 - qt if q0 is not None else None,
        "kl_nats": max(0.0, math.fsum(p * (l0 - lt) for p, l0, lt in zip(p0, baseline_logp, edited_logp))),
        "baseline_top_tool": tools[max(range(len(tools)), key=lambda i: baseline_logp[i])],
        "compressed_top_tool": tools[max(range(len(tools)), key=lambda i: edited_logp[i])],
    }


def budget(length, ratio):
    if not 0 < ratio <= 1:
        raise ValueError("Ratio must be in (0, 1]")
    return max(1, math.floor(length * ratio))


def compress(ids, method, ratio, seed=0):
    k = budget(len(ids), ratio)
    if method == "truncate":
        return ids[:k]
    if method == "truncate_end":
        return ids[-k:]
    if method == "random":
        positions = sorted(random.Random(seed).sample(range(len(ids)), k))
        return [ids[i] for i in positions]
    if method == "original":
        return list(ids)
    if method == "no_trace":
        return []
    raise ValueError(f"Unknown compression method {method}")


def replay_ids(snapshot, trace_ids, length_control="natural", filler_id=None):
    """Keep all non-trace token IDs fixed; optional filler controls suffix position."""
    if len(trace_ids) > len(snapshot["trace_ids"]):
        raise ValueError("Edited trace exceeds original length")
    if length_control not in ("natural", "padded"):
        raise ValueError("Unknown length control")
    edited = list(trace_ids)
    if length_control == "padded":
        if type(filler_id) is not int or filler_id < 0:
            raise ValueError("Padded condition needs a filler token ID")
        edited += [filler_id] * (len(snapshot["trace_ids"]) - len(edited))
    return snapshot["prefix_ids"] + edited + snapshot["suffix_ids"]


def subsequence_index(ids, part, start=0):
    for i in range(start, len(ids) - len(part) + 1):
        if ids[i:i + len(part)] == part:
            return i
    raise ValueError("Required reasoning delimiter not found")


def split_thinking(prompt_ids, generated_ids, tokenizer):
    """Preserve exact original token IDs, including all trace whitespace."""
    opening = tokenizer.encode("<think>", add_special_tokens=False)
    closing = tokenizer.encode("</think>", add_special_tokens=False)
    combined = prompt_ids + generated_ids
    # Templates can place <think> plus whitespace in the generation prompt.
    # Locate the current assistant header so old traces cannot be selected.
    header = tokenizer.encode("<|im_start|>assistant", add_special_tokens=False)
    current = 0
    cursor = 0
    while True:
        try:
            current = subsequence_index(prompt_ids, header, cursor)
            cursor = current + len(header)
        except ValueError:
            break
    start = subsequence_index(combined, opening, current) + len(opening)
    end = subsequence_index(combined, closing, start)
    if end == start:
        raise ValueError("Empty reasoning trace")
    body = tokenizer.decode(combined[end + len(closing):], skip_special_tokens=False)
    return combined[:start], combined[start:end], body


def parse_action(body):
    """Parse Qwen's native one-tool JSON or a user-facing text response."""
    import re
    for token in ("<|im_end|>", "<|endoftext|>"):
        body = body.removesuffix(token)
    body = body.strip()
    matches = re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", body, re.DOTALL)
    if matches:
        if len(matches) != 1 or not re.fullmatch(r"<tool_call>.*</tool_call>", body, re.DOTALL):
            raise ValueError("Require a single tool call without surrounding text")
        call = json.loads(matches[0])
        if not isinstance(call.get("name"), str) or not isinstance(call.get("arguments"), dict):
            raise ValueError("Malformed tool-call name or arguments")
        return call
    if "<tool_call>" in body or "</tool_call>" in body or not body:
        raise ValueError("Incomplete or empty action")
    return {"content": body}
