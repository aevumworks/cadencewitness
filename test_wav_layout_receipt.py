import tempfile,struct,hashlib,unittest
from pathlib import Path
from wav_layout_receipt import PCM_GUID,inventory,review
class WaveLayout(unittest.TestCase):
    def test_exact_samples_different_mask(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/'a.wav';b=p/'b.wav'
            def build(mask):
                fmt=struct.pack('<HHIIHHHHI',0xfffe,6,48000,576000,12,16,22,16,mask)+PCM_GUID
                data=struct.pack('<6h',1,2,3,4,5,6);body=b'WAVEfmt '+struct.pack('<I',len(fmt))+fmt+b'data'+struct.pack('<I',len(data))+data
                return b'RIFF'+struct.pack('<I',len(body))+body
            a.write_bytes(build(0x3f));b.write_bytes(build(0x60f));pin=hashlib.sha256(a.read_bytes()).hexdigest()
            self.assertTrue(review(a,a,pin)['matches']);self.assertFalse(review(a,b,pin)['matches']);self.assertTrue(review(a,b,pin)['pcm_bytes_match'])
            with self.assertRaises(ValueError):review(a,b,'0'*64)
            for mask in (0,1,0x8000003f):
                b.write_bytes(build(mask));self.assertRaises(ValueError,inventory,b)
            b.write_bytes(build(0x3f)[:-1]);self.assertRaises(ValueError,inventory,b)
