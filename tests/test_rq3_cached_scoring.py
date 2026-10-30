"""Offline numerical alignment and cache-isolation checks; no model download."""
from contextlib import nullcontext
from types import SimpleNamespace
import unittest

import numpy as np

from rq3.cached_hf import CachedHFBackend
from rq3.hf import HFBackend
from test_rq3_scoring import Tensor


class CachedScoringTests(unittest.TestCase):
    def backend(self):
        calls = []

        class Model:
            config = SimpleNamespace(max_position_embeddings=100)
            device = "cpu"

            def __call__(self, input_ids, attention_mask, use_cache,
                         logits_to_keep, past_key_values=None):
                # Deliberately mutate supplied history, just as a real KV cache
                # may be updated in place. Candidates must be isolated.
                history = [] if past_key_values is None else past_key_values
                before = list(history)
                logits = []
                for token in input_ids.value.tolist()[0]:
                    history.append(token)
                    weights = np.array([1 + ((sum(history) + i * 3) % 7) for i in range(4)], dtype=float)
                    logits.append(np.log(weights / weights.sum()))
                calls.append((input_ids.value.tolist()[0], before))
                return SimpleNamespace(logits=Tensor(np.array([logits])[:, -logits_to_keep:, :]),
                                       past_key_values=history)

        backend = CachedHFBackend.__new__(CachedHFBackend)
        backend.model = Model()
        backend.torch = SimpleNamespace(tensor=lambda values, **kw: Tensor(values),
                                        ones_like=lambda t: Tensor(np.ones_like(t.value)),
                                        inference_mode=nullcontext)
        return backend, calls

    def test_matches_full_forward_for_single_and_multiple_token_candidates(self):
        backend, _ = self.backend()
        prompt, candidates = [0, 1, 2], [[3], [1, 2], [2, 0, 1]]
        expected = HFBackend.score_tokens(backend, prompt, candidates)
        actual = backend.score_tokens(prompt, candidates)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)

    def test_prefills_once_and_isolates_branch_cache(self):
        backend, calls = self.backend()
        backend.score_tokens([0, 1, 2], [[1, 2], [3, 0, 1], [2]])
        self.assertEqual(calls, [([0, 1, 2], []),
                                 ([1], [0, 1, 2]), ([3, 0], [0, 1, 2])])

    def test_candidate_order_does_not_change_scores(self):
        backend, _ = self.backend()
        candidates = [[1, 2], [3, 0, 1], [2]]
        a = backend.score_tokens([0, 1, 2], candidates)
        b = backend.score_tokens([0, 1, 2], list(reversed(candidates)))
        np.testing.assert_allclose(a, list(reversed(b)), rtol=0, atol=1e-12)

    def test_rejects_overlong_context_before_prefill(self):
        backend, calls = self.backend()
        with self.assertRaises(ValueError):
            backend.score_tokens([0] * 99, [[1, 2, 3]])
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
