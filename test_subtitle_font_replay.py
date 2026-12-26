from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from subtitle_font_replay import replay

LATIN=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
CJK=Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")


class SubtitleFontReplayTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("ffmpeg") and
                         LATIN.is_file() and CJK.is_file(),"Linux FFmpeg and explicit fonts required")
    def test_actual_missing_cjk_fallback(self):
        filters=subprocess.check_output(["ffmpeg","-hide_banner","-filters"],stderr=subprocess.STDOUT,text=True)
        if "Render ASS subtitles" not in filters:
            self.skipTest("FFmpeg libass filter unavailable")
        r=replay(LATIN,CJK)
        self.assertEqual(r["with_cjk"]["unresolved_glyph_lines"],0)
        self.assertGreaterEqual(r["without_cjk"]["unresolved_glyph_lines"],4)
        self.assertGreater(r["different_pixels"],0)
        self.assertEqual(r["repeat_control_sha256"],r["with_cjk"]["sha256"])

if __name__=="__main__":
    unittest.main()
