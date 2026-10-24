"""Shared replay integration-contract tests; no real Prem export is simulated as evidence."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rq3.cli import evaluate
from rq3.core import compress, digest, write_jsonl
from rq3.shared import convert, describe, make_backend, source_rows


def manifest():
    return {"schema":"rq3.shared-import.v1", "source_repository":"https://example.invalid/synthetic-test-only",
            "source_branch":"rq4-helper-vs-reasoning", "source_commit":"a"*40,
            "model":"SYNTHETIC", "resolved_revision":"b"*40, "tokenizer_fingerprint":"c"*64,
            "domain":"demo", "expected_tool_count":2, "score_scope":"synthetic-exact-token-test",
            "trace_preprocessing":{"tool_names_stripped":True,"arguments_stripped":True,"procedure":"synthetic fixture, no live data"},
            "field_map":{"snapshot_id":"id","task_id":"task.id", "prefix_ids":"tokens.before",
                         "trace_ids":"tokens.trace","suffix_ids":"tokens.after",
                         "candidate_tools":"choices.names","candidate_token_ids":"choices.tokens","gold_tool":"gold"}}


def source():
    return {"id":"demo-0", "task":{"id":"0"}, "tokens":{"before":[1,2], "trace":list(b"abcdXfgh"), "after":[3,4]},
            "choices":{"names":["lookup","cancel"],"tokens":[[6,7],[8,9]]}, "gold":"lookup"}


class SharedBackend:
    metadata={"model":"SYNTHETIC", "resolved_revision":"b"*40, "tokenizer_fingerprint":"c"*64, "scorer_id":"synthetic-test"}
    encode=staticmethod(lambda text:list(text.encode()))
    decode=staticmethod(lambda ids:bytes(ids).decode())
    baseline_atol=1e-4

    def score_tokens(self, ids, candidate_token_ids):
        if candidate_token_ids != [[6,7],[8,9]]:
            raise ValueError("Candidate order/serialization changed")
        return [math.log(.8),math.log(.2)] if ord("X") in ids else [math.log(.3),math.log(.7)]


class SharedTests(unittest.TestCase):
    def test_import_preserves_tokens_candidates_and_label_meaning(self):
        raw=source()
        s=list(convert([raw],manifest(),"d"*64))[0]
        self.assertEqual(s["prefix_ids"],raw["tokens"]["before"])
        self.assertEqual(s["trace_ids"],raw["tokens"]["trace"])
        self.assertEqual(s["suffix_ids"],raw["tokens"]["after"])
        self.assertEqual(s["candidate_token_ids"],raw["choices"]["tokens"])
        self.assertEqual(s["gold_tool"],"lookup")
        self.assertNotIn("reference_tool",s)
        self.assertNotIn("acceptable_tools",s)
        self.assertEqual(s["source_provenance"]["source_record_sha256"],digest(raw))

    def test_gold_probability_is_separate_from_reviewed_q(self):
        s=list(convert([source()],manifest(),"d"*64))[0]
        rows=list(evaluate([s],SharedBackend(),[.5],[11],["natural"]))
        beginning=next(x for x in rows if x["method"]=="truncate")
        ending=next(x for x in rows if x["method"]=="truncate_end")
        self.assertAlmostEqual(beginning["p_gold_compressed"],.3)
        self.assertAlmostEqual(ending["p_gold_compressed"],.8)
        self.assertIsNone(ending["q_compressed"])
        self.assertIsNone(ending["observed_tool_agreement"])
        self.assertTrue(ending["gold_tool_accuracy"])

    def test_end_truncation_exact_budget_and_no_mutation(self):
        ids=list(range(12))
        self.assertEqual(compress(ids,"truncate_end",.25),[9,10,11])
        self.assertEqual(ids,list(range(12)))

    def test_shared_baseline_parity_check(self):
        raw=source()
        raw["baseline"]=[math.log(.8),math.log(.2)]
        m=manifest()
        m["field_map"]["source_baseline_logp"]="baseline"
        s=list(convert([raw],m,"d"*64))[0]
        rows=list(evaluate([s],SharedBackend(),[.5],[11],["natural"]))
        self.assertTrue(all(x["baseline_verification"]=="passed_against_source" for x in rows))
        s["source_baseline_logp"]=[math.log(.2),math.log(.8)]
        with self.assertRaisesRegex(ValueError,"verification failed"):
            list(evaluate([s],SharedBackend(),[.5],[11],["natural"]))

    def test_reject_invented_provenance_unstripped_traces_and_candidate_count(self):
        for key in ("source_commit","resolved_revision","tokenizer_fingerprint"):
            m=manifest()
            m[key]="REPLACE"
            with self.assertRaises(ValueError):
                list(convert([source()],m,"d"*64))
        m=manifest()
        m["trace_preprocessing"]["tool_names_stripped"]=False
        with self.assertRaisesRegex(ValueError,"preprocessing"):
            list(convert([source()],m,"d"*64))
        m=manifest()
        m["expected_tool_count"]=14
        with self.assertRaisesRegex(ValueError,"count"):
            list(convert([source()],m,"d"*64))

    def test_import_cli_and_private_schema_inspection(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d)
            write_jsonl(root/"input.jsonl",[source()])
            (root/"mapping.json").write_text(json.dumps(manifest()))
            command=[sys.executable,"-m","rq3.cli"]
            r=subprocess.run(command+["inspect-shared","--input",str(root/"input.jsonl")],check=True,capture_output=True,text=True)
            self.assertNotIn("abcd",r.stdout)
            subprocess.run(command+["import-shared","--input",str(root/"input.jsonl"),"--manifest",str(root/"mapping.json"),"--output",str(root/"snapshots.jsonl")],check=True,capture_output=True)
            self.assertEqual(json.loads((root/"snapshots.jsonl").read_text())["model"],"SYNTHETIC")

    def test_json_nested_array_supported_only_with_explicit_path(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            path=Path(d)/"nested.json"
            path.write_text(json.dumps({"export":{"items":[source()]}}))
            self.assertEqual(source_rows(path,"json","export.items"),[source()])
            with self.assertRaises(ValueError):
                source_rows(path,"json")

    def test_atomic_results_do_not_publish_failed_generators(self):
        def broken():
            yield {"first":"valid"}
            raise RuntimeError("GPU error")
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            path=Path(d)/"result.jsonl"
            with self.assertRaisesRegex(RuntimeError,"GPU error"):
                write_jsonl(path,broken())
            self.assertFalse(path.exists())
            write_jsonl(path,[{"complete":True}])
            with self.assertRaises(FileExistsError):
                write_jsonl(path,[{"overwrite":True}])
            self.assertEqual(json.loads(path.read_text()),{"complete":True})
            self.assertFalse(list(Path(d).glob("*.partial")))

    def test_actual_team_four_trial_cutoffs(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            path=Path(d)
            rows=[{"domain":"demo","task_id":str(successes),"trial":i,"reward":int(i<successes)} for successes in range(5) for i in range(4)]
            write_jsonl(path/"trials.jsonl",rows)
            subprocess.run([sys.executable,"-m","rq3.cli","stratify","--trials",str(path/"trials.jsonl"),"--output",str(path/"groups.jsonl")],check=True,capture_output=True)
            groups=[json.loads(line)["group"] for line in (path/"groups.jsonl").read_text().splitlines()]
            self.assertEqual(groups,["mostly_wrong","mixed","mixed","mixed","mostly_right"])

    def test_trusted_scorer_factory_contract(self):
        args=SimpleNamespace(model="SYNTHETIC",revision=None,backend="synthetic_team:create_backend",baseline_atol=1e-3)
        module=SimpleNamespace(create_backend=lambda model,revision:SharedBackend())
        with patch.dict(sys.modules,{"synthetic_team":module}):
            backend=make_backend(args,[{"resolved_revision":"b"*40}])
        self.assertEqual(backend.baseline_atol,1e-3)
        args.baseline_atol=1e-4  # reset the test class's shared default via a new instance below
        SharedBackend.baseline_atol=1e-4


if __name__=="__main__":
    unittest.main()
