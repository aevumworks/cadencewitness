import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from hdr_side_data_receipt import compare,projection,declarations
from color_metadata_receipt import probe as color_probe

ROOT=Path(__file__).resolve().parent


class HDRSideDataTests(unittest.TestCase):
    def test_exact_rationals_unknown_and_alignment(self):
        row={"side_data_type":"Mastering display metadata",
             **{k:"1/2" for k in ("red_x","red_y","green_x","green_y","blue_x","blue_y","white_point_x","white_point_y")},
             "min_luminance":"1/200","max_luminance":"1000"}
        cll={"side_data_type":"Content light level metadata","max_content":1000,"max_average":400}
        def p(rows,pts=0,time="1/1000"):
            return projection({"streams":[{"time_base":time}],"frames":[{"best_effort_timestamp":pts,"side_data_list":rows}]})
        a=p([row,cll]);b=p([{**row,"red_x":"25000/50000"},cll],time="1/25")
        self.assertTrue(compare(a,b,["mastering","content_light"])["matches"])
        self.assertFalse(compare(a,p([row,cll],pts=1),["mastering"])["timeline_matches"])
        missing=compare(a,p([]),["mastering","content_light"])
        self.assertFalse(missing["matches"]);self.assertFalse(missing["unavailable"])
        self.assertEqual(missing["fields"]["mastering"]["differences"],1)
        self.assertTrue(compare(p([]),p([]),["mastering"])["unavailable"])
        self.assertTrue(compare(p([{**cll,"max_content":0}]),a,["content_light"])["unavailable"])
        for rows in ([row,row],[{**row,"red_x":"2"}],[{**row,"max_luminance":"0"}],
                     [{**cll,"max_average":True}]):
            with self.assertRaises(ValueError):declarations(rows)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native FFmpeg required")
    def test_native_late_mastering_and_content_light_changes(self):
        encoders=subprocess.check_output(["ffmpeg","-hide_banner","-encoders"],text=True,stderr=subprocess.STDOUT)
        if "libx265" not in encoders:self.skipTest("native libx265 required")
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            def run(args):
                proc=subprocess.run(args,cwd=root,capture_output=True,timeout=30)
                self.assertEqual(proc.returncode,0,proc.stderr.decode(errors="replace"))
                return proc.stdout
            def encode(name,master,levels):
                path=root/(name+".mkv")
                params="lossless=1:pools=none:frame-threads=1:log-level=error:repeat-headers=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:range=limited"
                if master is not None:params+=f":master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L({master},50)"
                if levels is not None:params+=f":max-cll={levels}"
                run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i","testsrc2=size=64x64:rate=4:duration=1","-an",
                     "-vf","format=yuv420p10le","-c:v","libx265","-threads","1","-x265-params",params,
                     "-color_primaries","bt2020","-color_trc","smpte2084","-colorspace","bt2020nc","-color_range","tv",str(path)])
                return path
            def concat(name,first,second):
                text=root/(name+".txt");text.write_text(f"file '{first.name}'\nfile '{second.name}'\n",encoding="utf8")
                dest=root/(name+".mkv")
                run(["ffmpeg","-hide_banner","-loglevel","error","-f","concat","-safe","0","-i",str(text),"-map","0:v:0","-c","copy",str(dest)])
                return dest
            original=encode("original",10000000,"1000,400")
            master=encode("master",40000000,"1000,400")
            light=encode("light",10000000,"4000,1000")
            absent=encode("absent",None,None)
            reference=concat("reference",original,original)
            master_late=concat("master-late",original,master)
            light_late=concat("light-late",original,light)
            def pixels(path):
                return run(["ffmpeg","-hide_banner","-loglevel","error","-i",str(path),"-map","0:v:0","-pix_fmt","yuv420p10le","-f","rawvideo","-"])
            pixels_ref=pixels(reference)
            self.assertEqual(len(pixels_ref),8*64*64*3)
            for path in (master_late,light_late):
                self.assertEqual(pixels(path),pixels_ref)
                self.assertEqual(color_probe(path),color_probe(reference))
            self.assertEqual(pixels(original),pixels(absent))
            before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (reference,master_late,light_late,original,absent)}
            for a,b,status,master_diffs,cll_diffs in [(reference,reference,0,0,0),
                    (reference,master_late,1,4,0),(reference,light_late,1,0,4),
                    (original,absent,1,4,4),(absent,absent,2,0,0)]:
                proc=subprocess.run([sys.executable,"-S","-B",str(ROOT/"hdr_side_data_receipt.py"),str(a),str(b),
                    "--field","mastering","--field","content_light","--require-approved-sha256",before[a]],capture_output=True,timeout=30)
                self.assertEqual(proc.returncode,status,proc.stderr)
                result=json.loads(proc.stdout)
                self.assertTrue(result["timeline_matches"])
                self.assertEqual(result["fields"]["mastering"]["differences"],master_diffs)
                self.assertEqual(result["fields"]["content_light"]["differences"],cll_diffs)
                if b in (master_late,light_late):
                    field="mastering" if b==master_late else "content_light"
                    self.assertEqual(result["fields"][field]["first_difference"]["frame_index"],4)
                    self.assertEqual(result["fields"][field]["first_difference"]["pts_seconds"],"1")
            self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before})
            # A later recipient can check declarations without access to
            # the approved media itself. Source remains unchanged.
            contract=root/"approved-hdr.json";script=ROOT/"hdr_side_data_contract.py"
            cmd=[sys.executable,"-S","-B",str(script),"capture",str(reference),"--field","mastering",
                 "--field","content_light","--require-approved-sha256",before[reference],"--out",str(contract)]
            capture=subprocess.run(cmd,capture_output=True,timeout=30)
            self.assertEqual(capture.returncode,0,capture.stderr)
            result=json.loads(capture.stdout);raw=contract.read_bytes()
            self.assertEqual(result["runs"],1);self.assertEqual(result["frames"],8)
            self.assertLess(len(raw),reference.stat().st_size)
            self.assertEqual(result["contract_sha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual(subprocess.run(cmd,capture_output=True,timeout=30).returncode,2)
            self.assertEqual(contract.read_bytes(),raw)
            wrong=root/"wrong.json";bad=cmd.copy();bad[-1]=str(wrong);bad[bad.index(before[reference])]="0"*64
            self.assertEqual(subprocess.run(bad,capture_output=True,timeout=30).returncode,2)
            self.assertFalse(wrong.exists())
            unknown=cmd.copy();unknown[unknown.index(str(reference))]=str(absent);unknown[unknown.index(before[reference])]=before[absent];unknown[-1]=str(wrong)
            self.assertEqual(subprocess.run(unknown,capture_output=True,timeout=30).returncode,2)
            self.assertFalse(wrong.exists())
            same=root/"same-delivered.mkv";shutil.copyfile(reference,same)
            archive=root/"archive";archive.mkdir();hidden=archive/reference.name;reference.rename(hidden)
            self.assertFalse(reference.exists())
            refused=subprocess.run([sys.executable,"-S","-B",str(script),"verify",str(contract),str(same),
                "--require-contract-sha256","0"*64],capture_output=True,timeout=30)
            self.assertEqual(refused.returncode,2);self.assertEqual(refused.stdout,b"")
            for actual,status,field in ((same,0,None),(master_late,1,"mastering"),(light_late,1,"content_light")):
                proc=subprocess.run([sys.executable,"-S","-B",str(script),"verify",str(contract),str(actual),
                    "--require-contract-sha256",result["contract_sha256"]],capture_output=True,timeout=30)
                self.assertEqual(proc.returncode,status,proc.stderr);receipt=json.loads(proc.stdout)
                self.assertEqual(receipt["approved_sha256"],before[reference])
                if field:self.assertEqual(receipt["fields"][field]["first_difference"]["frame_index"],4)
            hidden.rename(reference);self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before})
