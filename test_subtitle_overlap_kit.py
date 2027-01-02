import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parent


class SubtitleKit(unittest.TestCase):
    def test_fixed_download(self):
        archive=ROOT/"subtitle-overlap-kit.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                         "d68e7105d143377f2626dabcb495a8ba5b1c3073689e3a8ac3f066cae72e5510")
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(archive) as z:
            d=Path(directory)
            expected={"approved.srt","projected.srt","raw-decoded.srt","stack-decoded.srt",
                      "README.md","LICENSE","subtitle_overlap_receipt.py"}
            self.assertEqual(set(z.namelist()),expected)
            for name in expected:
                if name.endswith(".srt"):
                    self.assertEqual(z.read(name),(ROOT/"subtitle-overlap-demo"/name).read_bytes())
            self.assertEqual(z.read("subtitle_overlap_receipt.py"),(ROOT/"subtitle_overlap_receipt.py").read_bytes())
            z.extractall(d)
            original={p.name:p.read_bytes() for p in d.iterdir()}
            pin=hashlib.sha256(original["approved.srt"]).hexdigest()
            cmd=[sys.executable,"-I","-S",str(d/"subtitle_overlap_receipt.py"),"approved.srt"]
            def run(name,code,project=False):
                args=cmd+[name,"--source-sha256",pin]+(["--project"] if project else [])
                r=subprocess.run(args,cwd=d,capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
            run("raw-decoded.srt",1)
            run("stack-decoded.srt",0)
            run("new.srt",0,True)
            run("new.srt",0)
            run("new.srt",2,True)
            self.assertEqual((d/"new.srt").read_bytes(),original["projected.srt"])
            self.assertEqual({n:(d/n).read_bytes() for n in original},original)
