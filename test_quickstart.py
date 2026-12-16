"""Exercise the exact offline demo shipped with the docs."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


class QuickstartTest(unittest.TestCase):
    def test_demo_matches_published_trace_certificates(self):
        root = Path(__file__).resolve().parent
        output = subprocess.check_output([sys.executable, "-B", "demo.py"], cwd=root)
        expected = json.loads((root / "observed-demo.json").read_text(encoding="utf-8"))
        self.assertEqual(json.loads(output), expected)
