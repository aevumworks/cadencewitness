"""Fictional red/blue lossless track remux and actual auto-selection trial."""
import json
from pathlib import Path
import subprocess
import tempfile
import sys

from video_role_receipt import run


def main():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        src = root / "approved.mkv"
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=96x64:r=6:d=1",
            "-f", "lavfi", "-i", "color=blue:s=192x128:r=6:d=1",
            "-map", "0:v", "-map", "1:v", "-c:v", "ffv1",
            "-disposition:v:0", "default", "-disposition:v:1", "0", str(src))
        cases = [
            ("copy", (0, 1), (1, 0), 0, [0]),
            ("reordered", (1, 0), (0, 1), 0, [0]),
            ("default_changed", (0, 1), (0, 1), 1, [1]),
            ("no_default", (0, 1), (0, 0), 1, [1]),
            ("duplicate", (0, 0), (1, 0), 2, [0]),
        ]
        output = []
        original = src.read_bytes()
        for name, order, flags, expected, selected in cases:
            dest = root / (name + ".mkv")
            cmd = ["ffmpeg", "-v", "error", "-i", str(src)]
            for i in order:
                cmd.extend(["-map", f"0:v:{i}"])
            cmd += ["-c", "copy", "-default_mode", "passthrough",
                    "-disposition:v:0", "default" if flags[0] else "0",
                    "-disposition:v:1", "default" if flags[1] else "0", str(dest)]
            run(*cmd)
            before = dest.read_bytes()
            result = subprocess.run([sys.executable, "-S", "-B",
                                     str(Path(__file__).with_name("video_role_receipt.py")),
                                     str(src), str(dest), "--primary", "0"],
                                    capture_output=True, timeout=90)
            report = json.loads(result.stdout)
            if (result.returncode != expected or report["actual_ffmpeg_auto_selected_approved_identity"] != selected
                    or src.read_bytes() != original or dest.read_bytes() != before):
                raise RuntimeError("unexpected native remux/selection result")
            output.append({"case": name, "exit": result.returncode, **report})
        print(json.dumps({"cases": output, "source_unchanged": True}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
