import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from subtitle_script_receipt import review


class ScriptReceiptTests(unittest.TestCase):
    def test_scoped_identity_not_track_ordinal_or_legacy_language(self):
        refs = [(["a"], "zh-Hans", True, False), (["b"], "zh-Hant", False, False)]
        actual = [(["b"], "chi", False, False), (["a"], "chi", True, False)]
        self.assertEqual(review(refs, actual, refs)["status"], "matches")
        swapped = [(["a"], "zh-Hant", True, False), (["b"], "zh-Hans", False, False)]
        self.assertEqual(review(refs, actual, swapped)["status"], "differs")
        missing = [(["a"], None, True, False), refs[1]]
        r = review(refs, actual, missing)
        self.assertEqual((r["status"], r["unverified_script_declarations"]), ("unverified", [0]))
        self.assertEqual(r["metadata_changes"], [])
        self.assertEqual(review(refs, actual, [(["a"], "zh-CN", True, False), refs[1]])["status"], "unverified")
        with self.assertRaises(ValueError):
            review(refs, actual, [refs[0], refs[0]])
        with self.assertRaises(ValueError):
            review(refs, actual, [(["a"], "zh-Hans", False, False), refs[1]])

    def test_duplicate_contract_member_refuses_before_native_access(self):
        from subtitle_role_receipt import read_contract
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('[{"srt":"a.srt","language":"zh-Hans","language":"zh-Hant","default":true,"forced":false}]',
                            encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate contract member"):
                read_contract(path, reject_duplicate_keys=True)

    @unittest.skipUnless(all(shutil.which(t) for t in ("ffprobe", "ffmpeg", "mkvmerge", "mkvextract", "mkvpropedit")),
                         "optional MKVToolNix and FFmpeg tools")
    def test_actual_cli_with_explicit_approval_and_remux(self):
        source = Path(__file__).resolve().with_name("subtitle_script_receipt.py")
        with TemporaryDirectory(prefix="script-cli-test-") as tmp:
            root = Path(tmp)
            paths = [root / "a.srt", root / "b.srt"]
            for p, word in zip(paths, ("请打开灯。", "請打開燈。")):
                p.write_text(f"1\n00:00:00,000 --> 00:00:01,000\n{word}\n\n", encoding="utf-8")
            contract = root / "contract.json"
            contract.write_text(json.dumps([{"srt": p.name, "language": label, "default": d, "forced": False}
                                            for p,label,d in zip(paths, ("zh-Hans","zh-Hant"), (True,False))]))
            candidates = {}
            def mux(name, order, tags, defaults=(True,False), legacy=False):
                out = root / (name+".mkv")
                args = ["mkvmerge","-q"] + (["--disable-language-ietf"] if legacy else []) + ["-o",str(out)]
                for i in order:
                    args += ["--language","0:"+tags[i],"--default-track-flag","0:"+str(int(defaults[i])),str(paths[i])]
                subprocess.run(args, check=True, capture_output=True)
                candidates[name] = out
            mux("correct",(0,1),("zh-Hans","zh-Hant"))
            mux("swapped",(0,1),("zh-Hant","zh-Hans"))
            mux("reordered",(1,0),("zh-Hans","zh-Hant"))
            mux("legacy",(0,1),("zh-Hans","zh-Hant"),legacy=True)
            mux("flags",(0,1),("zh-Hans","zh-Hant"),defaults=(False,True))
            mux("duplicate",(0,0),("zh-Hans","zh-Hant"))
            copied = root/"copied.mkv"
            subprocess.run(["ffmpeg","-v","error","-i",str(candidates["correct"]),"-map","0:s","-c","copy",
                            "-default_mode","passthrough",str(copied)],check=True,capture_output=True)
            candidates["copied"]=copied
            restored=root/"restored.mkv"
            shutil.copyfile(copied,restored)
            subprocess.run(["mkvpropedit",str(restored),"--edit","track:s1","--set","language=zh-Hans",
                            "--edit","track:s2","--set","language=zh-Hant"],check=True,capture_output=True)
            candidates["restored"]=restored
            for name, expected in {"correct":0,"swapped":1,"reordered":0,"legacy":2,
                                   "flags":1,"duplicate":2,"copied":2,"restored":0}.items():
                with self.subTest(name=name):
                    def snapshot():
                        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
                    before=snapshot()
                    proc=subprocess.run([sys.executable,"-S","-B",str(source),str(contract),str(candidates[name])],
                                        cwd=root,capture_output=True,text=True,timeout=30)
                    self.assertEqual(proc.returncode,expected,proc.stdout+proc.stderr)
                    self.assertEqual(json.loads(proc.stdout)["status"],{0:"matches",1:"differs",2:"unverified"}[expected])
                    self.assertEqual(snapshot(),before)
