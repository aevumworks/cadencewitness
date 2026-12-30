import hashlib,struct,tempfile,unittest,wave
from pathlib import Path
from audio_channel_receipt import compare_wav,main

def write(path,values,ch=1,rate=8000):
    with wave.open(str(path),"wb") as f:
        f.setparams((ch,2,rate,0,"NONE","not compressed"))
        f.writeframes(struct.pack("<"+"h"*len(values),*values))
class WavTests(unittest.TestCase):
    def test_exact_repeat_and_other_mismatches(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"a.wav";b=Path(d)/"b.wav";values=[0,1,-100,200]
            write(a,values);pin=hashlib.sha256(a.read_bytes()).hexdigest()
            write(b,values);self.assertTrue(compare_wav(a,b,pin)["matched"])
            write(b,[x for v in values for x in (v,v)])
            r=compare_wav(a,b,pin);self.assertFalse(r["matched"]);self.assertTrue(r["exact_mono_sample_repeat"])
            write(b,values+values);self.assertFalse(compare_wav(a,b,pin)["exact_mono_sample_repeat"])
            write(b,values,rate=16000);self.assertFalse(compare_wav(a,b,pin)["sample_rate_match"])
            write(b,values,ch=2);self.assertFalse(compare_wav(a,b,pin)["channel_count_match"])
            self.assertEqual(main([str(a),str(b),"--wav-pcm16","--require-reference-sha256",pin]),1)
            self.assertEqual(main([str(a),str(b),"--wav-pcm16"]),2)
            self.assertEqual(main([str(a),str(b),"--wav-pcm16","--require-reference-sha256","0"*64]),2)
            write(b,values);b.write_bytes(b.read_bytes()[:-1])
            self.assertEqual(main([str(a),str(b),"--wav-pcm16","--require-reference-sha256",pin]),2)
if __name__=="__main__":unittest.main()
