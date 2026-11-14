import unittest

from rq3.family_pilot import extract_trace, thinking_prefix, make_snapshot
from test_rq3_rq2_import import CharTokenizer


class FamilyPilotTests(unittest.TestCase):
    def test_native_opening_marker_is_not_duplicated(self):
        self.assertEqual(thinking_prefix("assistant\n<think>\n"), "assistant\n<think>\n")
        self.assertEqual(thinking_prefix("assistant\n"), "assistant\n<think>\n")

    def test_missing_closing_marker_is_not_fabricated(self):
        with self.assertRaisesRegex(ValueError, "No completed"):
            extract_trace("Still thinking lookup", ["lookup", "cancel"])

    def test_trace_sanitized_and_action_separate(self):
        trace, prediction = extract_trace('Use lookup for A123.\n</think>\n{"name":"lookup"}', ["lookup", "cancel"])
        self.assertEqual(trace, "Use [TOOL] for A123.")
        self.assertEqual(prediction, "lookup")

    def test_incorrect_or_missing_action_is_not_filtered_from_complete_trace(self):
        trace, prediction = extract_trace('Consider A123.</think>{"name":"cancel"}', ["lookup", "cancel"])
        tok = CharTokenizer()
        row = make_snapshot({"id":"t1_a0", "task_id":"1", "gold":"lookup"},
                            ["lookup", "cancel"], "assistant<think>\n", trace, prediction, tok,
                            {"model":"fake", "resolved_revision":"a"*40, "tokenizer_fingerprint":"fake"})
        self.assertEqual(row["reference_tool"], "cancel")
        self.assertEqual(row["gold_tool"], "lookup")
        self.assertEqual(row["prefix_ids"] + row["trace_ids"] + row["suffix_ids"],
                         tok.encode('assistant<think>\nConsider A123.\n</think>\n\n{"name": "'))
        self.assertEqual(row["candidate_token_ids"][0], tok.encode('lookup"'))
        self.assertIsNone(extract_trace("Think.</think>no valid action", ["lookup", "cancel"])[1])

    def test_empty_trace_rejected(self):
        with self.assertRaisesRegex(ValueError, "Empty"):
            extract_trace(" </think>", ["lookup", "cancel"])
