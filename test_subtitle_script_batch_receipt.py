import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from subtitle_script_batch_receipt import assess, read_plan


class ScriptBatchTests(unittest.TestCase):
    def test_manifest_rejects_duplicate_ids_paths_and_members(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "plan.json"
            a = {"id": "001", "contract": "a.json", "candidate": "a.mkv"}
            for rows in ([a, dict(a, candidate="b.mkv")],
                         [a, dict(a, id="002", candidate="./a.mkv")], [],
                         [dict(a, candidate="a.mp4")]):
                spec.write_text(json.dumps(rows))
                with self.assertRaises(ValueError):
                    read_plan(spec)
            spec.write_text('[{"id":"a","id":"b","contract":"a.json","candidate":"a.mkv"}]')
            with self.assertRaises(ValueError):
                read_plan(spec)
            spec.write_text(json.dumps([a, dict(a, id="002", candidate="b.mkv")]))
            self.assertEqual([i[0] for i in read_plan(spec)], ["001", "002"])

    def test_aggregate_never_drops_an_unverified_item(self):
        plan = [(x, Path("a.json"), Path(x+".mkv")) for x in ("a","b","c")]
        with patch("subtitle_script_batch_receipt.review_file",
                   side_effect=[{"status":"differs"},{"status":"unverified"},{"status":"matches"}]):
            r=assess(plan)
        self.assertEqual(r["status"],"unverified")
        self.assertEqual(r["input_ids_by_status"],{"matches":["c"],"differs":["a"],"unverified":["b"]})

    @unittest.skipUnless(all(shutil.which(t) for t in ("ffprobe","mkvmerge","mkvextract")),
                         "optional native tools")
    def test_actual_mixed_batch_continues_and_does_not_modify_inputs(self):
        source=Path(__file__).resolve().with_name("subtitle_script_batch_receipt.py")
        with TemporaryDirectory(prefix="script-batch-") as tmp:
            root=Path(tmp)
            for name,word in (("a","请打开灯。"),("b","請打開燈。")):
                (root/(name+".srt")).write_text("1\n00:00:00,000 --> 00:00:01,000\n"+word+"\n\n",encoding="utf-8")
            (root/"contract.json").write_text(json.dumps([
                {"srt":"a.srt","language":"zh-Hans","default":True,"forced":False},
                {"srt":"b.srt","language":"zh-Hant","default":False,"forced":False}]),encoding="utf-8")
            for name,labels,legacy in (("good",("zh-Hans","zh-Hant"),False),
                                       ("swapped",("zh-Hant","zh-Hans"),False),
                                       ("legacy",("zh-Hans","zh-Hant"),True)):
                cmd=["mkvmerge","-q"]+(["--disable-language-ietf"] if legacy else [])
                cmd+=["-o",str(root/(name+".mkv"))]
                for i,p in enumerate(("a.srt","b.srt")):
                    cmd+=["--language","0:"+labels[i],"--default-track-flag","0:"+str(int(i==0)),str(root/p)]
                subprocess.run(cmd,check=True,capture_output=True,timeout=30)
            manifest=root/"manifest.json"
            def run(names, expected):
                manifest.write_text(json.dumps([{"id":n,"contract":"contract.json","candidate":n+".mkv"}
                                                for n in names]),encoding="utf-8")
                def snapshot():
                    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
                before=snapshot()
                result=subprocess.run([sys.executable,"-S","-B",str(source),str(manifest)],
                                      cwd=root,capture_output=True,text=True,timeout=60)
                self.assertEqual(result.returncode,expected,result.stdout+result.stderr)
                self.assertEqual(snapshot(),before)
                return json.loads(result.stdout)
            mixed=run(["missing","swapped","legacy","good"],2)
            self.assertEqual(mixed["input_count"],4)
            self.assertEqual(mixed["input_ids_by_status"],{"matches":["good"],"differs":["swapped"],
                                                          "unverified":["missing","legacy"]})
            self.assertEqual(run(["good","swapped"],1)["status"],"differs")
            self.assertEqual(run(["good"],0)["status"],"matches")
