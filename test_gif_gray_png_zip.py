import io,json,tempfile,unittest
from pathlib import Path
from zipfile import ZipFile,ZipInfo
from gif_gray_png_zip import encode_png,decode_png,review,sha,publish,filename
FIX=Path(__file__).parent/'examples/gif-gray-demo'

class GrayZipTest(unittest.TestCase):
    def setUp(self):
        self.plan=(FIX/'approved.json').read_bytes()
        self.raw=(FIX/'grayscale-frames.zip').read_bytes()
        self.pin=sha(self.plan)

    def test_actual_archive_and_swapped_frames(self):
        self.assertTrue(review(self.raw,self.plan,self.pin)['matched'])
        self.assertEqual(review((FIX/'swapped-frames.zip').read_bytes(),self.plan,self.pin)['changed_ordinals'],[0,1])

    def test_exact_grayscale_png(self):
        for w,h in ((1,1),(5,4),(32,8)):
            pixels=bytes(i%256 for i in range(w*h))
            raw=encode_png(w,h,pixels)
            self.assertEqual(decode_png(raw),dict(shape=[h,w],dtype='uint8',sha256=sha(pixels)))
            broken=bytearray(raw);broken[33]^=1
            with self.assertRaises(ValueError):decode_png(bytes(broken))

    def test_extra_member_and_plan_pin(self):
        bad=io.BytesIO()
        with ZipFile(io.BytesIO(self.raw)) as a,ZipFile(bad,'w') as b:
            for n in a.namelist():b.writestr(n,a.read(n))
            b.writestr('extra.png',b'')
        self.assertEqual(review(bad.getvalue(),self.plan,self.pin)['reason'],'member roster')
        with self.assertRaises(ValueError):review(self.raw,self.plan,'0'*64)

    def test_exclusive_publish(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'result.zip'
            publish(path,self.raw)
            with self.assertRaises(FileExistsError):publish(path,b'not allowed')
            self.assertEqual(path.read_bytes(),self.raw)
