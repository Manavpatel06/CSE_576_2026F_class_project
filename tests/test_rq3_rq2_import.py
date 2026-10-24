import unittest

from rq3.from_rq2 import prepare,sanitize


class CharTokenizer:
    def apply_chat_template(self,messages,**kwargs):
        return "SYSTEM\n"+str(messages)+"\nASSISTANT\n"
    def encode(self,text,**kwargs):
        return [ord(x) for x in text]
    def decode(self,ids,**kwargs):
        return "".join(chr(x) for x in ids)
    def __call__(self,text,**kwargs):
        return {"input_ids":self.encode(text),"offset_mapping":[(i,i+1) for i in range(len(text))]}


class RQ2ImportTests(unittest.TestCase):
    def test_actual_name_cleaning_keeps_ids(self):
        text=sanitize("Use `get_reservation_details`.\nCheck GET-RESERVATION-DETAILS for A123.",["get_reservation_details"])
        self.assertEqual(text,"Use [TOOL]. Check [TOOL] for A123.")

    def test_source_serialization_and_gold_proxy(self):
        points=[{"id":"t0_a0","task_id":"0","gold":"lookup","messages":[{"role":"user","content":"help"}]}]
        traces=[{"id":"t0_a0","gold":"lookup","pred":"lookup","ok":True,"trace":"lookup A123."}]
        tools=[{"function":{"name":"lookup"}},{"function":{"name":"cancel"}}]
        metadata={"model":"SYNTHETIC","tokenizer_fingerprint":"test"}
        row=list(prepare(points,traces,tools,"policy",CharTokenizer(),metadata))[0]
        self.assertEqual(row["sanitized_trace_text"],"[TOOL] A123.")
        self.assertEqual(row["candidate_token_ids"][0],list(map(ord,'lookup"')))
        self.assertFalse(row["trace_preprocessing"]["arguments_stripped"])
        self.assertNotIn("acceptable_tools",row)
        self.assertEqual(row["snapshot_origin"],"manav_rq2_replay")

    def test_missing_context_and_failed_traces(self):
        traces=[{"id":"missing","ok":True,"gold":"lookup","pred":"lookup","trace":"check"}]
        with self.assertRaisesRegex(ValueError,"Missing decision-point"):
            list(prepare([],traces,[],"",CharTokenizer(),{}))
        self.assertEqual(list(prepare([],[{"ok":False}],[],"",CharTokenizer(),{})),[])


if __name__=="__main__":
    unittest.main()
