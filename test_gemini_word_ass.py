import hashlib,json,unittest
from gemini_word_ass import convert,centiseconds
def source():
    def w(word,start,end,left,right):
        return {"type":"word_info","text":word,"start_offset":start,"end_offset":end,"start_index":left,"end_index":right}
    return {"status":"completed","steps":[{"type":"model_output","content":[{"type":"text","text":"ONE TWO","annotations":[
        w("ONE","0.100s","0.340s",0,3),w("TWO","0.420s","0.760s",4,7)]}]}]}
def render(r):
    b=json.dumps(r).encode();return convert(b,hashlib.sha256(b).hexdigest(),0,0)
class TestGeminiASS(unittest.TestCase):
    def test_absolute_rounding(self):
        self.assertEqual([centiseconds(x) for x in (0,4_999_999,5_000_000,15_000_000)],[0,0,1,2])
    def test_preserve_gaps_and_text(self):
        a=render(source());events=[x for x in a.splitlines() if x.startswith("Dialogue:")]
        self.assertEqual(len(events),3)
        self.assertIn(r"{\c&H00FFFF&}ONE{\c&HFFFFFF&} TWO",events[0])
        self.assertIn("0:00:00.34,0:00:00.42",events[1]);self.assertTrue(events[1].endswith("ONE TWO"))
        self.assertIn(r"ONE {\c&H00FFFF&}TWO{\c&HFFFFFF&}",events[2])
    def test_invalid_timing(self):
        for start,end in (("0.200s","0.760s"),("0.420s","0.421s")):
            r=source();w=r["steps"][0]["content"][0]["annotations"][1];w["start_offset"]=start;w["end_offset"]=end
            with self.assertRaises(ValueError):render(r)
    def test_refuse_control_and_missing_span(self):
        r=source();r["steps"][0]["content"][0]["text"]="{ONE TWO}"
        with self.assertRaises(ValueError):render(r)
        r=source();r["steps"][0]["content"][0]["annotations"][0].pop("start_index")
        with self.assertRaises(ValueError):render(r)
    def test_utf8_word_spans(self):
        r=source();block=r["steps"][0]["content"][0];block["text"]="你好 TWO"
        block["annotations"][0].update(text="你好",end_index=6)
        block["annotations"][1].update(start_index=7,end_index=10)
        self.assertIn("你好",render(r))
