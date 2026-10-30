"""Checkpoint recovery, integrity and run-configuration tests."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from rq3.checkpoint import run_controls, run_lock
from test_rq3 import FakeBackend, sample


class CheckpointTests(unittest.TestCase):
    def points(self):
        a, b = sample(), sample()
        b["snapshot_id"] = "demo:0:1:1"
        b["task_id"] = "1"
        return [a, b]

    def test_resumes_after_failure_without_rescoring_completed_snapshot(self):
        class FailsAfterFirstPoint(FakeBackend):
            calls = 0
            def score(self, ids, tools):
                self.calls += 1
                if self.calls > 5:
                    raise RuntimeError("interrupted scorer")
                return super().score(ids, tools)

        class CountingBackend(FakeBackend):
            calls = 0
            def score(self, ids, tools):
                self.calls += 1
                return super().score(ids, tools)

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp, redirect_stdout(io.StringIO()):
            # One ratio, one seed, natural: baseline + four edited scorings = 5
            # calls per point. Interrupt immediately after point 1.
            failed = FailsAfterFirstPoint()
            with self.assertRaises(RuntimeError):
                run_controls(self.points(), failed, tmp, [.5], [11], ["natural"])
            self.assertEqual(len(list(Path(tmp).glob("point-*.jsonl"))), 1)
            self.assertFalse((Path(tmp) / "results.jsonl").exists())
            good = CountingBackend()
            result = run_controls(self.points(), good, tmp, [.5], [11], ["natural"])
            self.assertEqual(good.calls, 5)
            rows = [json.loads(line) for line in result.read_text().splitlines()]
            self.assertEqual(len(rows), 10)
            self.assertEqual(len({r["population_sha256"] for r in rows}), 1)
            good.calls = 0
            run_controls(self.points(), good, tmp, [.5], [11], ["natural"])
            self.assertEqual(good.calls, 0)

    def test_rejects_resume_with_changed_configuration(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp, redirect_stdout(io.StringIO()):
            run_controls(self.points(), FakeBackend(), tmp, [.5], [11], ["natural"])
            with self.assertRaisesRegex(ValueError, "configuration changed"):
                run_controls(self.points(), FakeBackend(), tmp, [.25], [11], ["natural"])

    def test_rejects_corrupted_completed_checkpoint(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp, redirect_stdout(io.StringIO()):
            run_controls(self.points(), FakeBackend(), tmp, [.5], [11], ["natural"])
            part = next(Path(tmp).glob("point-*.jsonl"))
            rows = part.read_text().splitlines()
            part.write_text("\n".join(rows[:-1]) + "\n")
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                run_controls(self.points(), FakeBackend(), tmp, [.5], [11], ["natural"])

    def test_failed_cache_parity_stops_before_any_checkpoint(self):
        class BadParity(FakeBackend):
            def verify_full_forward(self, snapshot, atol):
                return {"passed": False, "backend": self.metadata}
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp, redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "parity failed"):
                run_controls(self.points(), BadParity(), tmp, verify_cache=True)
            self.assertFalse(list(Path(tmp).glob("point-*.jsonl")))
            self.assertFalse((Path(tmp) / "results.jsonl").exists())
            self.assertTrue((Path(tmp) / "cache-parity.json").exists())

    def test_kernel_lock_blocks_concurrent_writer_and_releases_after_exception(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            with run_lock(Path(tmp)):
                with self.assertRaises(OSError):
                    with run_lock(Path(tmp)):
                        self.fail("Concurrent lock unexpectedly acquired")
            with run_lock(Path(tmp)):
                pass


if __name__ == "__main__":
    unittest.main()
