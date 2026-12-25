from fractions import Fraction
import unittest
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile

from timeline_receipt import (compare, require_duration, stream_duration,
                              require_geometry, stream_geometry)


class TimelineReceiptTests(unittest.TestCase):
    def test_middle_segment_shift_with_matching_endpoints(self):
        p = [Fraction(i * 100, 3) for i in range(180)]
        q = [x + (Fraction(50, 3) if 60 <= i < 120 else 0) for i, x in enumerate(p)]
        keys = [(1, str(i)) for i in range(180)]
        self.assertEqual(p[0], q[0])
        self.assertEqual(p[-1], q[-1])
        r = compare((p, keys), (q, keys))
        self.assertTrue(r["same_decoded_frame_sequence"])
        self.assertFalse(r["matched"])
        self.assertEqual(r["shifted_frames"], 60)
        self.assertEqual(r["offset_runs"], [
            {"first_frame": 60, "last_frame": 119, "frames": 60,
             "candidate_minus_reference_ms": "50/3"}
        ])

    def test_exact_match(self):
        item = ([Fraction(0), Fraction(100, 3)], [(1, "a"), (1, "b")])
        r = compare(item, item)
        self.assertTrue(r["matched"])
        self.assertEqual(r["shifted_frames"], 0)

    def test_refuse_content_alignment_after_reorder_or_deletion(self):
        p = [Fraction(0), Fraction(1)]
        keys = [(1, "a"), (1, "b")]
        for q, other in ((p, keys[::-1]), (p[:1], keys[:1])):
            r = compare((p, keys), (q, other))
            self.assertFalse(r["same_decoded_frame_sequence"])
            self.assertIsNone(r["offset_runs"])

    def test_split_offset_runs_and_negative(self):
        p = [Fraction(i) for i in range(5)]
        q = [Fraction(0), Fraction(1, 2), Fraction(2), Fraction(5, 2), Fraction(4)]
        keys = [(1, "a")] * 5
        self.assertEqual(compare((p, keys), (q, keys))["offset_runs"], [
            {"first_frame": 1, "last_frame": 1, "frames": 1,
             "candidate_minus_reference_ms": "-1/2"},
            {"first_frame": 3, "last_frame": 3, "frames": 1,
             "candidate_minus_reference_ms": "-1/2"},
        ])

    def test_mismatch_between_input_hash_and_pts_count(self):
        with self.assertRaises(ValueError):
            compare(([Fraction(0)], []), ([Fraction(0)], [(1, "a")]))


    def test_stream_duration_exact_units_and_missing_evidence(self):
        self.assertEqual(stream_duration({"streams":[{"time_base":"1/30000",
                                                      "duration_ts":60000}]}), Fraction(2000))
        self.assertEqual(stream_duration({"streams":[{"time_base":"1/90000",
                                                      "duration_ts":"180000"}]}), Fraction(2000))
        for bad in (None, "N/A", 0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                stream_duration({"streams":[{"time_base":"1/30000","duration_ts":bad}]})

    def test_duration_difference_is_independent_of_pts_and_content(self):
        item = ([Fraction(0)], [(1, "a")])
        prior = compare(item, item)
        result = require_duration(prior, Fraction(100, 3), Fraction(200, 3))
        self.assertTrue(prior["matched"])
        self.assertFalse(result["matched"])
        self.assertTrue(result["same_exact_pts"])
        self.assertTrue(result["same_decoded_frame_sequence"])
        self.assertEqual(result["candidate_stream_duration_ms"], "200/3")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools not installed")
class ActualDurationTests(unittest.TestCase):
    def test_same_decoded_frames_and_pts_different_stream_duration(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            before, after = root / "reference.mp4", root / "long.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "testsrc2=size=64x64:rate=30:duration=0.4","-an",
                            "-c:v","mpeg4","-bf","0","-video_track_timescale","30000",str(before)],
                           check=True,capture_output=True)
            subprocess.run(["ffmpeg","-v","error","-i",str(before),"-c","copy",
                            "-bsf:v",r"setts=duration=if(eq(N\,11)\,16000\,DURATION)",
                            str(after)],check=True,capture_output=True)
            cli = [sys.executable,str(Path(__file__).with_name("timeline_receipt.py"))]
            baseline = subprocess.run(cli+[str(before),str(after)], check=True,
                                      capture_output=True,text=True)
            self.assertTrue(json.loads(baseline.stdout)["matched"])
            strict = subprocess.run(cli+["--require-stream-duration",str(before),str(after)],
                                    capture_output=True,text=True)
            self.assertEqual(strict.returncode,1,strict.stderr)
            result=json.loads(strict.stdout)
            self.assertEqual(result["reference_stream_duration_ms"],"400")
            self.assertEqual(result["candidate_stream_duration_ms"],"900")
            self.assertTrue(result["same_exact_pts"])
            self.assertTrue(result["same_decoded_frame_sequence"])
            self.assertFalse(result["matched"])


class ReportedGeometryTests(unittest.TestCase):
    def test_rational_aspect_comparison_and_missing_evidence(self):
        def geom(sar):
            return stream_geometry({"streams":[{"width":160,"height":90,"sample_aspect_ratio":sar}]})
        a,b=geom("1:1"),geom("6:8")
        self.assertEqual(a["derived_aspect_ratio_before_rotation"],"16/9")
        self.assertEqual(b["derived_aspect_ratio_before_rotation"],"4/3")
        self.assertEqual(b,geom("3:4"))
        self.assertFalse(require_geometry({"matched":True},a,b)["matched"])
        self.assertFalse(require_geometry({"matched":False},a,a)["matched"])
        for invalid in (None,"N/A","0:1","1:0","1/1",1):
            with self.assertRaises(ValueError):
                geom(invalid)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools not installed")
class ActualGeometryTests(unittest.TestCase):
    def test_same_frames_pts_and_duration_different_reported_sar(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            before, after = root / "a.mp4", root / "b.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "testsrc2=size=160x90:rate=30:duration=0.4","-an",
                            "-c:v","mpeg4","-bf","0","-video_track_timescale","30000",str(before)],
                           check=True,capture_output=True)
            subprocess.run(["ffmpeg","-v","warning","-i",str(before),"-c","copy",
                            "-aspect","4:3",str(after)],check=True,capture_output=True)
            command=[sys.executable,str(Path(__file__).with_name("timeline_receipt.py")),
                     "--require-stream-duration"]
            baseline=subprocess.run(command+[str(before),str(after)],check=True,
                                    capture_output=True,text=True)
            self.assertTrue(json.loads(baseline.stdout)["matched"])
            strict=subprocess.run(command+["--require-reported-geometry",str(before),str(after)],
                                  capture_output=True,text=True)
            self.assertEqual(strict.returncode,1,strict.stderr)
            result=json.loads(strict.stdout)
            self.assertEqual(result["reference_reported_geometry"]["sample_aspect_ratio"],"1")
            self.assertEqual(result["candidate_reported_geometry"]["sample_aspect_ratio"],"3/4")
            self.assertTrue(result["same_exact_pts"])
            self.assertTrue(result["same_decoded_frame_sequence"])
            self.assertTrue(result["same_reported_stream_duration"])
            self.assertFalse(result["matched"])


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),
                     'FFmpeg tools not installed')
class ActualVideoStreamSelectionTests(unittest.TestCase):
    def test_explicit_stream_ordinals_apply_to_all_requested_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            reference,candidate,reordered=(root/f'{name}.mp4' for name in ('ref','changed','reordered'))
            for path,color in ((reference,'red'),(candidate,'green')):
                subprocess.run(['ffmpeg','-v','error','-nostdin',
                    '-f','lavfi','-i','color=c=blue:s=64x48:r=4:d=1',
                    '-f','lavfi','-i',f'color=c={color}:s=80x64:r=4:d=2',
                    '-map','0:v','-map','1:v','-c:v','mpeg4','-bf','0',
                    '-disposition:v:0','0','-disposition:v:1','default',str(path)],
                    check=True,capture_output=True)
                info=json.loads(subprocess.check_output(['ffprobe','-v','error',
                    '-select_streams','v','-show_entries','stream=index:stream_disposition=default',
                    '-of','json',str(path)],text=True))
                self.assertEqual([s['disposition']['default'] for s in info['streams']],[0,1])
            subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(reference),
                '-map','0:v:1','-map','0:v:0','-c','copy',
                '-disposition:v:0','default','-disposition:v:1','0',str(reordered)],
                check=True,capture_output=True)
            before={p:p.read_bytes() for p in (reference,candidate,reordered)}
            cli=[sys.executable,str(Path(__file__).with_name('timeline_receipt.py'))]
            def run(other,*flags,code=0):
                proc=subprocess.run(cli+[str(reference),str(other),*flags],capture_output=True,text=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                return json.loads(proc.stdout) if code!=2 else None
            baseline=run(candidate)
            self.assertTrue(baseline['matched'])
            self.assertEqual((baseline['reference_frames'],baseline['candidate_frames']),(4,4))
            opts=['--require-stream-duration','--require-reported-geometry','--require-display-matrix']
            changed=run(candidate,'--reference-video-stream','1','--video-stream','1',*opts,code=1)
            self.assertEqual((changed['reference_video_stream'],changed['candidate_video_stream']),(1,1))
            self.assertEqual((changed['reference_frames'],changed['candidate_frames']),(8,8))
            self.assertEqual(changed['reference_stream_duration_ms'],'2000')
            self.assertEqual(changed['candidate_reported_geometry']['width'],80)
            self.assertFalse(changed['same_noautorotate_frame_sequence'])
            self.assertTrue(changed['same_exact_pts'])
            matched=run(reordered,'--reference-video-stream','1','--video-stream','0',*opts)
            self.assertTrue(matched['matched'])
            self.assertEqual(matched['candidate_stream_duration_ms'],'2000')
            for invalid in ('-1','99'):
                run(candidate,'--video-stream',invalid,code=2)
            self.assertEqual({p:p.read_bytes() for p in before},before)
