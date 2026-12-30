import hashlib,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from av_source_receipt import review,digest
from av_source_replay import ff,make
@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires native FFmpeg")
class AVSourceTests(unittest.TestCase):
    def test_native_source_ownership(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);v=root/"video.mkv";a=root/"audio.mkv"
            make(v,32,2,"red",880,True,True);make(a,64,1,"blue",440,True,True)
            pins=(digest(v),digest(a))
            cases=[("good",["1:v:0","0:a:0"],0,(True,True)),("wrong",["0:v:0","1:a:0"],1,(False,False)),
                   ("wrong-audio",["1:v:0","1:a:0"],1,(True,False)),("wrong-video",["0:v:0","0:a:0"],1,(False,True)),
                   ("missing-video",["0:a:0"],1,(False,True)),("extra-audio",["1:v:0","0:a:0","1:a:0"],1,(True,False))]
            for name,maps,code,want in cases:
                out=root/(name+".mkv");ff("-i",a,"-i",v,*[x for m in maps for x in ("-map",m)],"-c","copy",out)
                before=digest(out);r=review(v,a,out,0,0,*pins)
                self.assertEqual((r["video_match"],r["audio_match"]),want)
                self.assertEqual(r["matched"],code==0)
                self.assertEqual(digest(out),before)
            with self.assertRaises(ValueError):review(v,a,root/"good.mkv",0,0,"0"*64,pins[1])
            with self.assertRaises(ValueError):review(v,a,root/"good.mkv",1,0,*pins)
            for name,code in (("good",0),("wrong",1)):
                p=subprocess.run([sys.executable,str(Path(__file__).with_name("av_source_receipt.py")),str(v),str(a),str(root/(name+".mkv")),"--video-ordinal","0","--audio-ordinal","0","--require-video-sha256",pins[0],"--require-audio-sha256",pins[1]],capture_output=True,text=True,timeout=60)
                self.assertEqual(p.returncode,code,p.stderr)
                self.assertIs(json.loads(p.stdout)["matched"],code==0)
            self.assertEqual((digest(v),digest(a)),pins)
if __name__=="__main__":unittest.main()
