"""Offline correctness checks; no model downloads or benchmark claims."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rq3.core import (SCHEMA, budget, compress, digest, metrics, normalize, parse_action,
                      replay_ids, split_thinking, validate_snapshot, write_jsonl)
from rq3.cli import aggregate, evaluate, load_external, load_labels


class CharacterTokenizer:
    def encode(self, text, **kwargs):
        return list(text.encode("utf-8"))

    def decode(self, ids, **kwargs):
        return bytes(ids).decode("utf-8")


class FakeBackend:
    metadata = {"model":"SYNTHETIC", "tokenizer_fingerprint":"character-tokenizer", "resolved_revision":None}
    encode = staticmethod(lambda text:list(text.encode()))

    def score(self, ids, tools):
        return [math.log(.8), math.log(.2)] if ord("X") in ids else [math.log(.3), math.log(.7)]


def sample():
    return {"schema":SCHEMA, "snapshot_id":"demo:0:0:1", "domain":"demo", "task_id":"0", "trial":0,
            "model":"SYNTHETIC", "tokenizer_fingerprint":"character-tokenizer", "resolved_revision":None,
            "prefix_ids":[1,2], "trace_ids":list(b"abcdXfgh"), "suffix_ids":[3,4],
            "candidate_tools":["lookup", "cancel"], "reference_tool":"lookup", "data_kind":"synthetic_demo"}


class CompressionTests(unittest.TestCase):
    def test_fixed_context_and_position_control(self):
        s = sample()
        shortened = compress(s["trace_ids"], "truncate", .5)
        for control in ("natural", "padded"):
            ids = replay_ids(s, shortened, control, 46)
            self.assertEqual(ids[:2], s["prefix_ids"])
            self.assertEqual(ids[-2:], s["suffix_ids"])
        self.assertEqual(len(replay_ids(s, shortened, "padded", 46)), len(replay_ids(s, s["trace_ids"])))
        self.assertEqual(s, sample())  # Interventions must not mutate the snapshot.

    def test_random_deletion_preserves_order_and_reproducibility(self):
        ids = list(range(100))
        result = compress(ids, "random", .25, 42)
        self.assertEqual(len(result), 25)
        self.assertEqual(result, sorted(result))
        self.assertEqual(result, compress(ids, "random", .25, 42))
        self.assertNotEqual(result, compress(ids, "random", .25, 43))
        self.assertEqual(budget(3, .25), 1)

    def test_metric_sign_and_kl(self):
        p0, pt = normalize([math.log(.8),math.log(.2)]), normalize([math.log(.3),math.log(.7)])
        m = metrics(["a","b"], p0, pt, ["a"])
        self.assertAlmostEqual(m["delta_q"], .5)
        self.assertAlmostEqual(m["kl_nats"], .8*math.log(.8/.3)+.2*math.log(.2/.7))
        self.assertIsNone(metrics(["a","b"], p0, pt)["q0"])
        self.assertAlmostEqual(metrics(["a","b"], p0, pt, ["a","b"])["delta_q"], 0)

    def test_extreme_logits_are_stable(self):
        p0, pt = normalize([-10000,-11000]), normalize([-12000,-10000])
        self.assertTrue(all(math.isfinite(x) for x in pt))
        self.assertGreater(metrics(["a","b"],p0,pt)["kl_nats"],1000)

    def test_original_trace_is_identity_and_unlabeled_is_not_accuracy(self):
        rows = list(evaluate([sample()],FakeBackend(),[.5,.25],[11,22,33,44,55],["natural","padded"]))
        self.assertEqual(len(rows),32)
        originals = [x for x in rows if x["method"]=="original"]
        self.assertTrue(all(x["kl_nats"]==0 and x["q0"] is None for x in originals))
        self.assertTrue(all(x["prompt_tokens"]==12 for x in rows if x["length_control"]=="padded"))

    def test_exact_length_controls_for_summaries(self):
        ext = {(sample()["snapshot_id"],"summary",.5):{"text":"ab", "provenance":{"model":"other","procedure":"test"}}}
        rows = list(evaluate([sample()],FakeBackend(),[.5],[11],["natural"],external=ext))
        paired = [x for x in rows if "summary" in x["method"]]
        self.assertEqual(len(paired),4)
        self.assertTrue(all(x["retained_tokens"]==2 for x in paired))

    def test_reject_oversized_external_and_tokenizer_mismatch(self):
        ext = {(sample()["snapshot_id"],"summary",.25):{"text":"abcd", "provenance":{}}}
        with self.assertRaisesRegex(ValueError,"budget"):
            list(evaluate([sample()],FakeBackend(),[.25],[11],["natural"],external=ext))
        changed = sample()
        changed["tokenizer_fingerprint"] = "wrong"
        with self.assertRaisesRegex(ValueError,"tokenizer"):
            list(evaluate([changed],FakeBackend(),[.5],[11],["natural"]))

    def test_reviewed_label_guard_and_external_provenance(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            path = Path(d)/"labels.jsonl"
            write_jsonl(path,[{"snapshot_id":sample()["snapshot_id"],"acceptable_tools":["lookup"]}])
            with self.assertRaisesRegex(ValueError,"reviewed_by"):
                load_labels(path,{sample()["snapshot_id"]:sample()})
            external = Path(d)/"external.jsonl"
            write_jsonl(external,[{"snapshot_id":sample()["snapshot_id"],"snapshot_sha256":digest(sample()),
                                  "method":"tokenskip","ratio":.5,"text":"ab", "provenance":{"model":"qwen","procedure":"test"}}])
            with self.assertRaisesRegex(ValueError,"checkpoint"):
                load_external(external,{sample()["snapshot_id"]:sample()},[.5])

    def test_aggregates_tasks_equally(self):
        rows = list(evaluate([sample()],FakeBackend(),[.5],[11],["natural"]))
        row = dict(rows[0])
        row["q0"] = row["q_compressed"] = 0
        second = dict(row, task_id="second", snapshot_id="second", q0=1, q_compressed=1)
        result = aggregate([row]*10+[second])
        self.assertEqual(result[0]["mean_q_compressed"],.5)

    def test_snapshot_validation(self):
        s=sample()
        s["candidate_tools"]=["lookup","lookup"]
        with self.assertRaises(ValueError):
            validate_snapshot(s)

    def test_native_call_parser(self):
        body='<tool_call>\n{"name":"lookup","arguments":{"id":"A123"}}\n</tool_call><|im_end|>'
        self.assertEqual(parse_action(body)["arguments"],{"id":"A123"})
        self.assertEqual(parse_action("Can you confirm your ID?<|im_end|>")["content"],"Can you confirm your ID?")
        for invalid in ("<tool_call>{", body+body, 'text <tool_call>{"name":"a","arguments":{}}</tool_call>'):
            with self.assertRaises(ValueError):
                parse_action(invalid)

    def test_split_preserves_current_trace_and_whitespace(self):
        tok=CharacterTokenizer()
        prompt=tok.encode("<|im_start|>assistant\n<think>OLD</think>answer<|im_end|><|im_start|>assistant\n<think>\n")
        generated=tok.encode("  NEW\n</think>\n\n<tool_call>{}</tool_call>")
        prefix,trace,body=split_thinking(prompt,generated,tok)
        self.assertEqual(tok.decode(trace),"\n  NEW\n")
        self.assertTrue(tok.decode(prefix).endswith("<think>"))
        self.assertIn("<tool_call>",body)

    def test_report_and_stratification_cli(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            path=Path(d)
            results=list(evaluate([sample()],FakeBackend(),[.5],[11],["natural"]))
            write_jsonl(path/"results.jsonl",results)
            subprocess.run([sys.executable,"-m","rq3.cli","report","--results",str(path/"results.jsonl"),"--output",str(path/"report")],check=True,capture_output=True)
            self.assertTrue((path/"report"/"synthetic_demo-demo-standalone_generated-natural.png").is_file())
            write_jsonl(path/"trials.jsonl",[{"domain":"demo","task_id":"a","trial":i,"reward":int(i==0)} for i in range(5)])
            subprocess.run([sys.executable,"-m","rq3.cli","stratify","--trials",str(path/"trials.jsonl"),"--output",str(path/"groups.jsonl")],check=True,capture_output=True)
            self.assertEqual(json.loads((path/"groups.jsonl").read_text())["group"],"mostly_wrong")


if __name__ == "__main__":
    unittest.main()
