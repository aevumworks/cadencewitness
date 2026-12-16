import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class InputModeTest(unittest.TestCase):
    def run_cli(self, *options, input_bytes=None):
        script = Path(__file__).with_name("trace.py")
        return subprocess.run([sys.executable, "-B", str(script),
                               "--min-gap-ms", "100/3", *options],
                              input=input_bytes, capture_output=True)

    def test_file_and_stdin_match_positional(self):
        data = ["1000", "1033", "1066", "1099", "1132", "1166", "1200"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace file.txt"
            path.write_bytes(("\ufeff" + "\r\n".join(data)).encode("utf-8"))
            for tail in (("--error-ms", ".5"), ("--sensitivity",),
                         ("--error-ms", ".5", "--count-short", "1")):
                want = self.run_cli(*tail, *data)
                self.assertEqual(want.returncode, 0, want.stderr)
                for inp in (self.run_cli(*tail, "--input", str(path)),
                            self.run_cli(*tail, "--input", "-", input_bytes=path.read_bytes())):
                    self.assertEqual(inp.returncode, 0, inp.stderr)
                    self.assertEqual(inp.stdout, want.stdout)

    def test_preserve_order_duplicates_and_sign(self):
        source = b"-7\n-7\n-9/1\n"
        got = self.run_cli("--error-ms", "0", "--input", "-", input_bytes=source)
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertEqual(json.loads(got.stdout)["verdict"], "inconsistent")

    def test_reject_ambiguous_or_incomplete_input(self):
        for data, text in ((b"", b"at least one timestamp"),
                           (b"1\n\n2", b"input line 2"),
                           (b"1\n1/0", b"input line 2"),
                           (b"\xff", b"utf-8")):
            r = self.run_cli("--sensitivity", "--input", "-", input_bytes=data)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn(text, r.stderr)
            self.assertFalse(r.stdout)
        r = self.run_cli("--sensitivity", "--input", "-", "10", input_bytes=b"1")
        self.assertEqual(r.returncode, 2)
        self.assertIn(b"not both", r.stderr)
        self.assertEqual(self.run_cli("--sensitivity").returncode, 2)
