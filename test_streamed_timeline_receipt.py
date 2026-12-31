from fractions import Fraction as F
import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from frame_repeats import parse_framehash
from timeline_receipt import compare, compare_framehash_streams, compare_video, read_video


def fixture(n,offset=0,mutate=False):
    lines=["#hash: SHA256","#tb 0: 1/1000"]
    for i in range(n):
        h=hashlib.sha256(str(i+int(mutate and i==0)).encode()).hexdigest()
        lines.append(f"0, {i+offset}, {i+offset}, 1, 16, {h}")
    return "\n".join(lines)+"\n"


class StreamedTimelineTests(unittest.TestCase):
    def test_parity(self):
        for n,m in ((9,9),(9,8),(8,9)):
            for offset in (0,3):
                for mutate in (False,True):
                    a,b=fixture(n),fixture(m,offset,mutate)
                    before,after=parse_framehash(a),parse_framehash(b)
                    self.assertEqual(compare_framehash_streams(before[0],io.StringIO(a),after[0],io.StringIO(b)),
                                     compare(before,after))

    def test_late_invalidity_after_content_mismatch(self):
        a=fixture(10);b=fixture(10,mutate=True)
        p=[F(i) for i in range(10)]
        for wrong in (b.replace("0, 9, 9,", "0, 9, 10,"),b.rsplit("\n",2)[0]+"\n",b+"invalid\n",b.replace("#hash: SHA256","#hash: MD5")):
            with self.assertRaises(ValueError):
                compare_framehash_streams(p,io.StringIO(a),p,io.StringIO(wrong))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires native FFmpeg")
class StreamedTimelineNativeTests(unittest.TestCase):
    def test_actual_native_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a,b,c=(root/name for name in ("a.mkv","b.mkv","c.mkv"))
            for path,source,n in ((a,"testsrc2=size=32x32:rate=25",12),
                                  (b,"color=blue:size=32x32:rate=25",12),
                                  (c,"testsrc2=size=32x32:rate=25",11)):
                subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",source,
                                "-frames:v",str(n),"-c:v","ffv1","-y",str(path)],check=True)
            for path in (a,b,c):
                before=a.read_bytes(),path.read_bytes()
                self.assertEqual(compare_video(a,path),compare(read_video(a),read_video(path)))
                self.assertEqual((a.read_bytes(),path.read_bytes()),before)
