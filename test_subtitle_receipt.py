from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from subtitle_receipt import parse, compare, read_subtitles
from timeline_receipt import compare as compare_video, read_video


class SubtitleReceiptTests(unittest.TestCase):
    def test_exact_time_base_and_invalid_packets(self):
        h = "SHA256:" + "a" * 64
        def data(base, pts, duration):
            return {"streams":[{"codec_name":"subrip","time_base":base}],
                    "packets":[{"pts":pts,"duration":duration,"size":5,"data_hash":h}]}
        a,b = parse(data("1/1000",200,500)),parse(data("1/90000",18000,45000))
        self.assertTrue(compare(a,b)["matched"])
        for malformed in (data("0/1",200,500),data("1/0",200,500),data("1/1000",200,0),data("1/1000",None,500)):
            with self.assertRaises((ValueError,ZeroDivisionError)):
                parse(malformed)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "optional FFmpeg tools")
    def test_actual_video_unchanged_subtitle_shift_and_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def run(*args):
                subprocess.run(args,check=True,capture_output=True)
            base=root/"base.mkv"
            run("ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=96x64:rate=10:duration=3",
                "-an","-c:v","ffv1",str(base))
            srt="1\n00:00:00,200 --> 00:00:00,700\nCue A\n\n2\n00:00:01,000 --> 00:00:01,500\nCue B\n\n3\n00:00:02,000 --> 00:00:02,500\nCue C\n"
            variants={"good":srt,"shift":srt.replace("00:00:01,000 --> 00:00:01,500","00:00:01,200 --> 00:00:01,700"),
                      "changed":srt.replace("Cue B","Cue X")}
            for name,text in variants.items():
                subtitle=root/f"{name}.srt";subtitle.write_text(text,encoding="utf-8")
                run("ffmpeg","-v","error","-i",str(base),"-i",str(subtitle),"-map","0:v:0",
                    "-map","1:s:0","-c","copy","-an",str(root/f"{name}.mkv"))
            ref=root/"good.mkv"
            for name in variants:
                path=root/f"{name}.mkv"
                self.assertTrue(compare_video(read_video(ref),read_video(path))["matched"])
                r=compare(read_subtitles(ref),read_subtitles(path))
                self.assertEqual(r["matched"],name=="good")
                if name=="shift":
                    self.assertEqual(r["changed_timing_positions"],[{"packet":1,"start_offset_ms":"200","duration_offset_ms":"0"}])
                if name=="changed":
                    self.assertIsNone(r["changed_timing_positions"])
                cmd=[sys.executable,str(Path(__file__).with_name("subtitle_receipt.py")),str(ref),str(path)]
                self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0 if name=="good" else 1)
            self.assertEqual(subprocess.run(cmd[:2]+[str(base),str(ref)],capture_output=True).returncode,2)
            # Compare an independent approved SRT with the delivered track.
            source=root/"good.srt"
            for name,code in (("good",0),("shift",1),("changed",1)):
                direct=cmd[:2]+[str(source),str(root/f"{name}.mkv")]
                self.assertEqual(subprocess.run(direct,capture_output=True).returncode,code)
            # A multi-track delivery can place the intended track second.
            bilingual=root/"two-track.mkv"
            run("ffmpeg","-v","error","-i",str(base),"-i",str(root/"changed.srt"),
                "-i",str(source),"-map","0:v:0","-map","1:s:0","-map","2:s:0",
                "-c","copy","-an",str(bilingual))
            direct=cmd[:2]+[str(source),str(bilingual)]
            self.assertEqual(subprocess.run(direct,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(direct+["--subtitle-stream","1"],capture_output=True).returncode,2)
            self.assertEqual(subprocess.run(direct+["--subtitle-stream","1","--reference-subtitle-stream","0"],
                                            capture_output=True).returncode,0)
