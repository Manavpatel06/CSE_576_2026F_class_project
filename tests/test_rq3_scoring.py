"""Numerically check teacher-forcing alignment with a tiny simulated causal LM."""
from contextlib import nullcontext
import math
from types import SimpleNamespace
import unittest

import numpy as np

from rq3.hf import HFBackend, RQ2FullBackend


class Tensor:
    def __init__(self, value):
        self.value = np.asarray(value)
        self.device = "cpu"

    @property
    def shape(self):
        return self.value.shape

    def __getitem__(self, item):
        return Tensor(self.value[item])

    def float(self):
        return self

    def unsqueeze(self, axis):
        return Tensor(np.expand_dims(self.value, axis))

    def log_softmax(self, axis):
        values = self.value - np.max(self.value, axis=axis, keepdims=True)
        return Tensor(values - np.log(np.exp(values).sum(axis=axis, keepdims=True)))

    def gather(self, axis, indices):
        return Tensor(np.take_along_axis(self.value, indices.value, axis=axis))

    def sum(self):
        return Tensor(self.value.sum())

    def item(self):
        return self.value.item()


class ScoreAlignmentTest(unittest.TestCase):
    def test_sum_all_candidate_tokens_with_correct_causal_shift(self):
        transitions = np.array([[.25,.25,.25,.25], [.4,.3,.2,.1], [.1,.1,.2,.6], [.1,.2,.3,.4]])
        calls = []

        class Model:
            config = SimpleNamespace(max_position_embeddings=100)
            device = "cpu"

            def __call__(self, input_ids, attention_mask, use_cache, logits_to_keep):
                calls.append(input_ids.value.tolist()[0])
                # Logits at position i predict the token after input_ids[i].
                logits = np.log(transitions[input_ids.value])
                return SimpleNamespace(logits=Tensor(logits[:, -logits_to_keep:, :]))

        backend = HFBackend.__new__(HFBackend)
        backend.model = Model()
        backend.torch = SimpleNamespace(tensor=lambda values, **kw:Tensor(values),
                                        ones_like=lambda t:Tensor(np.ones_like(t.value)),
                                        inference_mode=nullcontext)
        backend.encode = lambda text: {"\"a\",": [2,3], "\"b\",": [1]}[text]
        scores = backend.score([0,1], ["a","b"])
        self.assertAlmostEqual(scores[0],math.log(.2)+math.log(.6))
        self.assertAlmostEqual(scores[1],math.log(.3))
        self.assertEqual(calls, [[0,1,2],[0,1]])


    def test_rq2_full_scorer_includes_quote_and_ignores_post_quote_logits(self):
        calls = []
        class Model:
            device = "cpu"
            config = SimpleNamespace(max_position_embeddings=100)

            def __call__(self, inputs, use_cache, logits_to_keep):
                calls.append((inputs.value.tolist()[0], use_cache, logits_to_keep))
                return SimpleNamespace(logits=Tensor(np.log([[
                    [.1,.1,.6,.2], [.1,.1,.1,.7], [.97,.01,.01,.01],
                ]])))

        backend = RQ2FullBackend.__new__(RQ2FullBackend)
        backend.model = Model()
        backend.torch = SimpleNamespace(tensor=lambda x, **kw: Tensor(x), no_grad=nullcontext)
        self.assertAlmostEqual(backend.score_tokens([0,1], [[2,3]])[0], math.log(.6) + math.log(.7))
        self.assertEqual(calls, [([0,1,2,3], False, 3)])


if __name__ == "__main__":
    unittest.main()
