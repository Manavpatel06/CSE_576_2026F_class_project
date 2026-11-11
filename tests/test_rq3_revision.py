"""Pin verification must not trust a request alone or follow config symlinks."""
from pathlib import Path
import unittest

from rq3.hf import verified_snapshot_directory


class SnapshotRevisionTests(unittest.TestCase):
    def test_accepts_exact_model_and_revision_directory(self):
        revision = "a" * 40
        path = Path("cache/models--Qwen--Qwen3-14B/snapshots") / revision / "config.json"
        self.assertEqual(verified_snapshot_directory(path, "Qwen/Qwen3-14B", revision), path.parent)

    def test_rejects_different_snapshot_model_and_non_pinned_request(self):
        path = Path("cache/models--Qwen--Qwen3-14B/snapshots") / ("a" * 40) / "config.json"
        for model, revision in [("Qwen/Qwen3-14B", "b" * 40),
                                ("Qwen/Qwen3-8B", "a" * 40),
                                ("Qwen/Qwen3-14B", "main")]:
            with self.subTest(model=model, revision=revision), self.assertRaises(ValueError):
                verified_snapshot_directory(path, model, revision)

    def test_rejects_blob_path_and_arbitrary_directory(self):
        for path in ["cache/models--Qwen--Qwen3-14B/blobs/config.json",
                     "cache/" + "a" * 40 + "/config.json"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                verified_snapshot_directory(path, "Qwen/Qwen3-14B", "a" * 40)
