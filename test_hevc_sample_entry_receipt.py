import hashlib,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from hevc_sample_entry_receipt import config,sample,parse_hex_dump

ROOT=Path(__file__).resolve().parent


class HEVCParserTests(unittest.TestCase):
    def test_length_delimited_sample_and_config_headers(self):
        a=b"\x40\x01";b=b"\x42\x01";c=b"\x44\x01"
        data=b"\x01"+b"\x00"*20+b"\x03\x03"+b"".join(bytes([128|kind])+b"\x00\x01\x00\x02"+nal for kind,nal in ((32,a),(33,b),(34,c)))
        width,counts,complete=config(data)
        self.assertEqual((width,dict(counts),complete),(4,{32:1,33:1,34:1},{32:True,33:True,34:True}))
        self.assertEqual(dict(sample(b"\x00\x00\x00\x02"+a+b"\x00\x00\x00\x02"+c,4)),{32:1,34:1})
        self.assertEqual(parse_hex_dump("\n00000000: 4001 4201  ....\n",4),a+b)
        for invalid in (data[:-1],data+b"x",b"\x00"+data[1:]):
            with self.assertRaises(ValueError):config(invalid)
        for invalid in (b"",b"\x00",b"\x00\x00\x00\x03"+a,b"\x00\x00\x00\x02\x80\x01"):
            with self.assertRaises(ValueError):sample(invalid,4)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native FFmpeg required")
class HEVCNativeTests(unittest.TestCase):
    def test_native_tag_only_relabel_and_parameter_set_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"repeat.mp4";renamed=root/"relabel.mp4";filtered=root/"filtered.mp4"
            def ff(*args):return subprocess.run(["ffmpeg","-v","error",*map(str,args)],capture_output=True,check=True,timeout=30).stdout
            ff("-f","lavfi","-i","testsrc2=size=96x64:rate=8:duration=1","-an","-c:v","libx265",
               "-x265-params","pools=1:frame-threads=1:log-level=error:repeat-headers=1","-tag:v","hev1",source)
            ff("-i",source,"-map","0:v:0","-c","copy","-tag:v","hvc1",renamed)
            ff("-i",source,"-map","0:v:0","-c","copy","-bsf:v","filter_units=remove_types=32|33|34","-tag:v","hvc1",filtered)
            def frames(p):return ff("-i",p,"-map","0:v:0","-f","framemd5","-")
            def packets(p):
                raw=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_packets","-show_data_hash","sha256",
                   "-show_entries","packet=pts,dts,duration,size,data_hash","-of","json",str(p)])
                return json.loads(raw)["packets"]
            self.assertEqual(frames(source),frames(renamed))
            self.assertEqual(frames(source),frames(filtered))
            self.assertEqual(packets(source),packets(renamed))
            self.assertNotEqual(packets(source),packets(filtered))
            for p,code,tag,affected in ((source,1,"hev1",1),(renamed,1,"hvc1",1),(filtered,0,"hvc1",0)):
                proc=subprocess.run([sys.executable,str(ROOT/"hevc_sample_entry_receipt.py"),str(p)],capture_output=True,timeout=30)
                self.assertEqual(proc.returncode,code,proc.stderr)
                r=json.loads(proc.stdout)
                self.assertEqual(r["codec_tag"],tag)
                self.assertEqual(r["packets_with_inband_parameters"],affected)
                self.assertTrue(r["native_packet_hashes_verified"])
                self.assertEqual(r["matches"],code==0)
                self.assertEqual(r["packets"],8)
