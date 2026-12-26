import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from webvtt_settings_receipt import compare,parse,read

VTT="""WEBVTT

cue-a
00:00:00.000 --> 00:00:01.000 line:10% position:20% align:start size:40%
First cue

cue-b
00:00:01.000 --> 00:00:02.000 line:80% position:70% align:end size:30%
Second cue
"""


class WebVTTSettingsTests(unittest.TestCase):
    def test_missing_hash_or_duplicate_type_is_unavailable(self):
        digest="SHA256:"+"0"*64
        packet={"pts":0,"duration":1000,"size":"1","data_hash":digest,
                "side_data_list":[{"side_data_type":"WebVTT Settings","data_hash":digest}]}
        report={"streams":[{"codec_name":"webvtt","time_base":"1/1000"}],"packets":[packet]}
        record=parse(report)
        self.assertTrue(compare(record,record)["matched"])
        for entries in ([{"side_data_type":"WebVTT Settings"}],
                        packet["side_data_list"]*2,
                        [{"side_data_type":"Unknown","data_hash":digest}]):
            changed=copy.deepcopy(report);changed["packets"][0]["side_data_list"]=entries
            with self.assertRaises(ValueError):parse(changed)
        with self.assertRaises(ValueError):compare([(record[0][0],None,None)],record)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native FFmpeg optional")
    def test_actual_native_cue_side_data_loss(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"source.vtt";changed=root/"changed.vtt"
            copied=root/"copy.vtt";srt=root/"middle.srt";roundtrip=root/"roundtrip.vtt"
            src.write_text(VTT,encoding="utf-8")
            changed.write_text(VTT.replace("line:10% position:20%","line:90% position:50%"),encoding="utf-8")
            for cmd in (["-i",str(src),"-c:s","copy",str(copied)],["-i",str(src),str(srt)],
                        ["-i",str(srt),str(roundtrip)]):
                subprocess.run(["ffmpeg","-v","error",*cmd],check=True,capture_output=True,timeout=20)
            original=read(src)
            raw=src.read_bytes()
            for path,code,ids,settings in ((copied,0,[],[]),(changed,1,[],[0]),
                                           (roundtrip,1,[0,1],[0,1])):
                report=compare(original,read(path))
                self.assertTrue(report["same_exact_timing"])
                self.assertTrue(report["same_payload_sequence"])
                self.assertEqual(report["changed_id_indices"],ids)
                self.assertEqual(report["changed_settings_indices"],settings)
                cli=subprocess.run([sys.executable,str(Path(__file__).with_name("webvtt_settings_receipt.py")),
                                    str(src),str(path)],capture_output=True,text=True,timeout=30)
                self.assertEqual(cli.returncode,code,cli.stderr)
                self.assertEqual(json.loads(cli.stdout),report)
            self.assertEqual(src.read_bytes(),raw)
