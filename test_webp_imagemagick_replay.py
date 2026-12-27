import importlib.util
import shutil
import subprocess
import unittest


@unittest.skipUnless(importlib.util.find_spec("PIL") and shutil.which("magick"),"optional Pillow and ImageMagick 7 CLI")
class WebPImageMagickTests(unittest.TestCase):
    def test_native_alpha_channel_order(self):
        from PIL import features
        if not features.check("webp"):
            self.skipTest("Pillow libwebp unavailable")
        version=subprocess.check_output(["magick","-version"],text=True).splitlines()[0]
        if "7.1.1-43" not in version:
            self.skipTest("observed ImageMagick version")
        from webp_imagemagick_replay import replay
        result=replay()
        self.assertEqual(len(result["rows"]),16)
        for row in result["rows"]:
            loses=row["kind"]=="transparent" and row["blend"]=="replace" and row["mode"]!="alpha_before"
            self.assertEqual(row["rgba_matches"],not loses,row)
            self.assertEqual(row["different_pixel_indices"],[10,15] if loses else [],row)
            self.assertEqual(row["lost_transparency_pixel_indices"],[10,15] if loses else [],row)
