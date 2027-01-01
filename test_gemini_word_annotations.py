import hashlib,json,unittest
from gemini_word_annotations import ledger

def record():
    return {"status":"completed","steps":[{"type":"model_output","content":[{"type":"text","text":"你好 world!","annotations":[
        {"type":"word_info","text":"你好","start_index":0,"end_index":6,"start_offset":"0.000000001s","end_offset":"0.400s","speaker":"spk:0","language_code":"zh"}]}]}]}
def read(r):
    raw=json.dumps(r).encode();return ledger(raw,hashlib.sha256(raw).hexdigest())
class TestWords(unittest.TestCase):
    def test_exact(self):
        r=read(record());w=r["words"][0];self.assertEqual((w["start_ns"],w["span_text"],w["language_code"]),(1,"你好","zh"))
    def test_invalid_utf8_span(self):
        r=record();r["steps"][0]["content"][0]["annotations"][0]["end_index"]=4
        with self.assertRaises(ValueError):read(r)
    def test_no_word_and_bad_pin(self):
        r=record();r["steps"]= []
        with self.assertRaises(ValueError):read(r)
        with self.assertRaises(ValueError):ledger(b"{}","0"*64)
    def test_reversed_and_missing(self):
        r=record();r["steps"][0]["content"][0]["annotations"][0]["start_offset"]="1s"
        with self.assertRaises(ValueError):read(r)
        r=record();r["steps"][0]["content"][0]["annotations"][0].pop("end_offset")
        with self.assertRaises(ValueError):read(r)
