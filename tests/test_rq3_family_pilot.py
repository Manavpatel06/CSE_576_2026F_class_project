import unittest

from rq3.family_pilot import extract_trace, thinking_prefix, make_snapshot, generation_options, inspect_completion
from rq3.family_pilot import render_task, USER_INSTRUCTION
from test_rq3_rq2_import import CharTokenizer


class FamilyPilotTests(unittest.TestCase):
    def test_prose_with_one_fenced_action_recovered_but_format_flagged(self):
        audit = inspect_completion('Think.</think>The next step is lookup.\n```json\n'
                                   '{"name":"lookup","arguments":{"id":"A"}}\n```<|im_end|>', ["lookup"])
        self.assertEqual(audit["generated_tool"], "lookup")
        self.assertEqual(audit["action_status"], "valid_tool_json_with_prose")
        self.assertFalse(audit["json_only_compliant"])

    def test_multiple_fenced_or_outside_candidates_rejected(self):
        for action in ['```json\n{"name":"lookup"}\n```\n```json\n{"name":"cancel"}\n```',
                       '{"name":"cancel"}\n```json\n{"name":"lookup"}\n```']:
            with self.subTest(action=action):
                self.assertIsNone(inspect_completion('Think.</think>' + action,
                                                     ["lookup", "cancel"])["generated_tool"])

    def test_user_payload_survives_template_that_drops_system(self):
        class DropsSystem:
            def apply_chat_template(self, messages, **kwargs):
                return "".join(m["content"] for m in messages if m["role"] == "user") + "assistant<think>\n"
        prefix, checks = render_task(DropsSystem(), "Policy XYZ", '{"conversation":[]}', "user-v2")
        self.assertTrue(all(checks.values()))
        self.assertIn(USER_INSTRUCTION, prefix)
        self.assertIn("Policy XYZ", prefix)
        self.assertTrue(prefix.endswith("assistant<think>\n"))
        with self.assertRaisesRegex(ValueError, "dropped"):
            render_task(DropsSystem(), "Policy XYZ", '{"conversation":[]}', "legacy-v1")

    def test_missing_payload_is_rejected(self):
        class DropsPayload:
            def apply_chat_template(self, messages, **kwargs):
                return USER_INSTRUCTION + "Policy XYZ"
        with self.assertRaisesRegex(ValueError, "dropped"):
            render_task(DropsPayload(), "Policy XYZ", '{"conversation":["unique frozen context"]}', "user-v2")

    def test_quoted_marker_and_restarted_reasoning_rejected(self):
        completion = ('Quoted </think> and {"name":"tool_name"}.'
                      '</think><think>Use lookup.</think>{"name":"lookup"}')
        audit = inspect_completion(completion, ["lookup"])
        self.assertFalse(audit["boundary_valid"])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            extract_trace(completion, ["lookup"])

    def test_clarification_is_not_a_tool_call(self):
        audit = inspect_completion('Think.</think>Could you provide an ID?<|im_end|>', ["lookup"])
        self.assertTrue(audit["boundary_valid"])
        self.assertEqual(audit["action_status"], "no_single_json_action")
        self.assertIsNone(audit["generated_tool"])

    def test_json_arguments_and_end_marker_accepted(self):
        audit = inspect_completion('Think.</think>{"name":"lookup","arguments":{"id":"A"}}<|im_end|>', ["lookup"])
        self.assertEqual(audit["generated_tool"], "lookup")

    def test_prose_examples_do_not_count_as_actions(self):
        audit = inspect_completion('Think.</think>Example {"name":"lookup"}. Done.', ["lookup"])
        self.assertIsNone(audit["generated_tool"])

    def test_sampling_is_opt_in_and_greedy_omits_sampling_arguments(self):
        self.assertEqual(generation_options(1536), {"do_sample": False, "max_new_tokens": 1536})
        self.assertEqual(generation_options(4096, .8, .95, 50),
                         {"do_sample": True, "max_new_tokens": 4096, "temperature": .8,
                          "top_p": .95, "top_k": 50})

    def test_invalid_sampling_settings_rejected(self):
        for values in [(0, 0, .95, 20), (100, float("nan"), .95, 20),
                       (100, -.1, .95, 20), (100, .8, 1.1, 20), (100, .8, .95, -1)]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                generation_options(*values)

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
