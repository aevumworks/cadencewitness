import unittest
from checked_animation_encode import validate


class OptionRosterTest(unittest.TestCase):
    def test_exact_count_and_poster(self):
        self.assertEqual(validate(3,"GIF",[100,120,140])["duration"],[100,120,140])
        self.assertEqual(validate(3,"PNG",[100,120],default_image=True,disposal=[0,1],blend=[0,1]),
                         {"duration":[100,120],"disposal":[0,1],"blend":[0,1],"default_image":True})
        for a in ([100],[100,120,140]):
            with self.assertRaisesRegex(ValueError,"exactly 2"):
                validate(3,"PNG",a,default_image=True)

    def test_invalid_not_broadcast(self):
        for args,kw in [((3,"GIF",[100,121,140]),{}),((3,"GIF",[100]*3),{"blend":[0]*3}),
                        ((3,"WEBP",[100]*3),{"disposal":[0]*3}),((3,"AVIF",[100]*3),{"default_image":True}),
                        ((3,"PNG",[100]*3),{"disposal":[0,3,0]}),((3,[],[100]*3),{})]:
            with self.subTest(args=args,kw=kw),self.assertRaises(ValueError):
                validate(*args,**kw)


if __name__=="__main__":
    unittest.main()
