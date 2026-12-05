import math
import unittest

from rq3.cli import evaluate
from rq3.core import digest
from rq3.summary_finish import CheckedBackend, METHODS, validate_summary, render_summary_prompt
from test_rq3 import CharacterTokenizer, FakeBackend, sample


class SummaryFinishTests(unittest.TestCase):
    def test_action_only_placeholder_json_is_not_a_reasoning_summary(self):
        text = '{"name":"[TOOL]","arguments":{"reservation_id":"ABC"}}'
        for candidate in [text, '```json\n' + text + '\n```']:
            with self.subTest(candidate=candidate), self.assertRaisesRegex(ValueError, 'Action-only'):
                validate_summary(candidate, CharacterTokenizer(), 1000, 'Check [TOOL] ABC', ['lookup'])

    def test_template_outer_whitespace_trim_allowed_but_source_loss_rejected(self):
        class Trim:
            def apply_chat_template(self, messages, **kwargs):
                return 'user:' + messages[0]['content'].strip() + '\nassistant:'
        text = 'Summarize:\n\nunique source body\n '
        _, check = render_summary_prompt(Trim(), text)
        self.assertTrue(check['body_preserved'])
        self.assertTrue(check['outer_whitespace_trimmed'])
        class DropSource:
            def apply_chat_template(self, messages, **kwargs):
                return 'Summarize:\n\nassistant:'
        with self.assertRaisesRegex(ValueError, 'beyond outer whitespace'):
            render_summary_prompt(DropSource(), text)

    def test_budget_rejection_never_clips_and_names_cannot_be_added(self):
        tok = CharacterTokenizer()
        self.assertEqual(validate_summary("ab", tok, 2, "abcd", ["lookup"]), [97, 98])
        for text in ("abc", "", "<think>x</think>"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate_summary(text, tok, 2, "abcd", ["lookup"])
        with self.assertRaisesRegex(ValueError, "introduces"):
            validate_summary("lookup", tok, 20, "inspect [TOOL]", ["lookup"])

    def test_filtered_evaluation_scores_only_summary_and_matched_controls(self):
        class CountingBackend(FakeBackend):
            def __init__(self):
                self.calls = []

            def score(self, ids, tools):
                self.calls.append(ids)
                return super().score(ids, tools)
        s = sample()
        external = {(s["snapshot_id"], "summary", ratio):
                    {"text": text, "provenance": {"model": "other", "procedure": "test"}}
                    for ratio, text in [(.5, "ab"), (.25, "a")]}
        backend = CountingBackend()
        result = list(evaluate([s], backend, [.5, .25], [11, 22, 33, 44, 55],
                               ["natural"], external=external, methods=METHODS))
        self.assertEqual(len(result), 17)
        self.assertEqual(len(backend.calls), 17)
        self.assertEqual({r["method"] for r in result}, METHODS)
        for ratio in [.5, .25]:
            matched = [r for r in result if r["target_ratio"] == ratio]
            self.assertEqual(len({r["retained_tokens"] for r in matched}), 1)

    def test_fresh_baseline_guard_detects_probability_drift(self):
        s = sample()
        s["candidate_token_ids"] = [[10], [20]]
        class Backend:
            metadata = dict(FakeBackend.metadata)

            def score_tokens(self, ids, candidates):
                return [math.log(.8), math.log(.2)]
        old = {s["snapshot_id"]: dict(snapshot_sha256=digest(s), candidate_tools=s["candidate_tools"],
                                     backend=Backend.metadata, candidate_logp=[math.log(.8), math.log(.2)])}
        checked = CheckedBackend(Backend(), [s], old)
        ids = s["prefix_ids"] + s["trace_ids"] + s["suffix_ids"]
        checked.score_tokens(ids, s["candidate_token_ids"])
        self.assertAlmostEqual(checked.errors[s["snapshot_id"]], 0)
        old[s["snapshot_id"]]["candidate_logp"] = [math.log(.5), math.log(.5)]
        with self.assertRaisesRegex(ValueError, "mismatch"):
            CheckedBackend(Backend(), [s], old).score_tokens(ids, s["candidate_token_ids"])


if __name__ == "__main__":
    unittest.main()
