import shutil,unittest
from fractions import Fraction
from strict_movie_duration import assess

class StrictMovieTests(unittest.TestCase):
    def test_exact_exclusive_boundary_and_disagreement(self):
        stream=[{"index":0,"id":"0x1","codec_type":"video","time_base":"1/240000"}]
        for n,past in ((1438,False),(1439,True)):
            end=Fraction(n*10010,240000)
            frames=[{"stream_index":0,"pts":i*10010,"duration":10010} for i in range(n)]
            r=assess((end,{1:{"kind":"video","start":Fraction(0),"end":end}}),stream,frames,Fraction(60))
            self.assertEqual(r["under_limit"],not past)
        frames=[{"stream_index":0,"pts":0,"duration":14400000}]
        r=assess((Fraction(60),{1:{"kind":"video","start":Fraction(0),"end":Fraction(60)}}),stream,frames,Fraction(60))
        self.assertFalse(r["under_limit"])
        frames[0]["duration"]-=1
        r=assess((Fraction(60),{1:{"kind":"video","start":Fraction(0),"end":Fraction(60)}}),stream,frames,Fraction(60))
        self.assertIsNone(r["under_limit"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native tools required")
    def test_native_picture_audio_and_leading_edit(self):
        from strict_movie_duration_replay import run
        r=run();rows=r["cases"]
        self.assertEqual([r["movie_end"] for r in rows],["719719/12000","1440439/24000","720019/12000","60"])
        self.assertTrue(rows[0]["under_limit"]);self.assertFalse(rows[1]["under_limit"])
        self.assertIsNot(rows[2]["under_limit"],True)
        self.assertFalse(rows[3]["under_limit"])
        self.assertEqual(rows[3]["tracks"][1]["decoded_samples"],2880000)
        self.assertTrue(r["files_unchanged"] and r["frame_payload_same_for_remuxes"])
if __name__=="__main__":unittest.main()
