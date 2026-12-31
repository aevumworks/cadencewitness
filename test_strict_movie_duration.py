import shutil,unittest
from fractions import Fraction
from strict_movie_duration import assess,aac_packets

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

    def test_aac_priming_packet_and_tail_must_be_corroborated(self):
        track={"media_start":1024,"media_scale":48000,"start":Fraction(0),"end":Fraction(1025,48000)}
        packets=[{"stream_index":1,"pts":-1024,"duration":1024,"side_data_list":[{"side_data_type":"Skip Samples","skip_samples":1024,"discard_padding":0}]},
                 {"stream_index":1,"pts":0,"duration":1024},{"stream_index":1,"pts":1024,"duration":1}]
        self.assertEqual(len(aac_packets(packets,1,track,48000,Fraction(1,48000))),2)
        with self.assertRaises(ValueError):aac_packets(packets[1:],1,track,48000,Fraction(1,48000))
        with self.assertRaises(ValueError):aac_packets(packets[:-1],1,track,48000,Fraction(1,48000))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native tools required")
    def test_native_aac_priming_and_padded_tail(self):
        from strict_aac_duration_replay import run
        rows=run()["cases"]
        self.assertEqual([r["under_limit"] for r in rows],[True,False,False])
        self.assertEqual([r["movie_end"] for r in rows],["719719/12000","60","2880001/48000"])
        for r in rows:
            a=r["tracks"][1]
            self.assertEqual(a["presented_samples"],r["source_samples"])
            self.assertEqual(a["priming_samples"],1024)
            self.assertTrue(0<=a["discarded_tail_samples"]<1024)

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
