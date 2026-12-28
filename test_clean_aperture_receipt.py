import struct,unittest
from clean_aperture_receipt import inspect_moov,compare,SCOPE
def box(k,payload):return struct.pack(">I4s",8+len(payload),k)+payload
def moov(values,duplicate=False):
    sample=bytearray(78);struct.pack_into(">HH",sample,24,96,64)
    if values is not None:
        clap=box(b"clap",struct.pack(">IIIIiIiI",*values));sample+=clap+(clap if duplicate else b"")
    stsd=box(b"stsd",b"\0"*4+struct.pack(">I",1)+box(b"avc1",sample))
    return box(b"moov",box(b"trak",box(b"mdia",box(b"hdlr",b"\0"*8+b"vide")+box(b"minf",box(b"stbl",stsd)))))
class CleanApertureTests(unittest.TestCase):
    def test_exact_rational_and_presence(self):
        a=inspect_moov(moov((80,1,48,1,3,2,-3,2)))
        b=inspect_moov(moov((160,2,96,2,6,4,-6,4)))
        self.assertEqual(a,b);self.assertTrue(compare({"scope":SCOPE,**a},b)["matched"])
        self.assertFalse(compare({"scope":SCOPE,**a},inspect_moov(moov(None)))["matched"])
        self.assertEqual(a["clean_aperture"]["vertical_offset"],"-3/2")
    def test_invalid_and_ambiguous(self):
        with self.assertRaises(ValueError):inspect_moov(moov((80,0,48,1,0,1,0,1)))
        with self.assertRaises(ValueError):inspect_moov(moov((80,1,48,1,0,1,0,1),True))
        with self.assertRaises(ValueError):inspect_moov(moov(None)[:-1])
        with self.assertRaises(ValueError):compare({},inspect_moov(moov(None)))
