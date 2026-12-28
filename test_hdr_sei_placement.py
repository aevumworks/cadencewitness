from collections import Counter
import unittest
from hdr_sei_placement import sei_types,from_sample,from_config,placement


def nal(messages,kind=39):
    raw=b"".join(bytes([t,n])+b for t,n,b in messages)+b"\x80"
    out=bytearray()
    zeros=0
    for b in raw:
        if zeros>=2 and b<=3:
            out.append(3);zeros=0
        out.append(b)
        zeros=zeros+1 if b==0 else 0
    return bytes([kind<<1,1])+out


def sample(nalu):
    return len(nalu).to_bytes(4,"big")+nalu


class SEIPlacementTests(unittest.TestCase):
    def test_distinct_selected_messages_and_unrelated_sei(self):
        mastering=(137,24,b"\x00"*24)
        light=(144,4,b"\x00\x00\x03\x02")
        other=(5,4,b"\x01\x02\x03\x04")
        mixed=nal([mastering,light,other])
        self.assertEqual(sei_types(mixed),Counter({137:1,144:1}))
        self.assertEqual(from_sample(sample(nal([other],40)),4),Counter())
        h=bytearray(23);h[0]=1;h[21]=3;h[22]=1
        configuration=bytes(h)+bytes([39,0,1])+len(mixed).to_bytes(2,"big")+mixed
        w,c=from_config(configuration)
        self.assertEqual(w,4)
        for s,a,expected in ((Counter(),0,True),(Counter({137:1}),1,False)):
            self.assertEqual(placement(c,s,packets=1,affected=a)["matches"],expected)
        self.assertFalse(placement(Counter({137:1}),Counter(),packets=1,affected=0)["matches"])
        self.assertFalse(placement(Counter(),Counter({137:1,144:1}),packets=1,affected=1)["matches"])

    def test_invalid_and_extended_message_header(self):
        extended=bytes([78,1,255,1,255,1])+bytes([7])*256+b"\x80"
        self.assertEqual(sei_types(extended),Counter())
        for n in (b"\x4e\x01\x89\x01\x00\x80",b"\x4e\x01\x05\x01",b"\x4e\x01\x05\xff",
                  b"\x4e\x01\x05\x04\x00\x00\x03\x04\x80"):
            with self.subTest(n=n),self.assertRaises(ValueError):
                sei_types(n)
