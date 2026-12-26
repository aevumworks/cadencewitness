"""Native FFmpeg drawtext frame-ordinal versus literal timecode-label replay."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ORDINALS = (1799, 1800, 17982, 18000)
EXPECTED = {
    "drop": ("00:00:59;29", "00:01:00;02", "00:10:00;00", "00:10:00;18"),
    "non_drop": ("00:00:59:29", "00:01:00:00", "00:09:59:12", "00:10:00:00"),
}
FRAME_BYTES = 256 * 64 * 3 // 2
DRAW = "drawtext=fontfile=font.ttf:fontsize=24:fontcolor=white:x=12:y=12:"


def escape(label):
    return label.replace(":", "\\:")


def render(cwd, option, count):
    return subprocess.check_output(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
         "color=c=black:s=256x64:r=30000/1001", "-vf", DRAW + option,
         "-fps_mode", "passthrough", "-frames:v", str(count),
         "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"], cwd=cwd, timeout=60)


def replay(font):
    with TemporaryDirectory(prefix="timecode-label-replay-") as tmp:
        root = Path(tmp)
        shutil.copyfile(font, root / "font.ttf")
        select = "+".join(f"eq(n\\,{n})" for n in ORDINALS)
        by_mode = {}
        for mode, start in (("drop", "00:00:00;00"),
                            ("non_drop", "00:00:00:00")):
            dynamic = render(root, f"timecode='{escape(start)}':rate=30000/1001,select={select}",
                             len(ORDINALS))
            if len(dynamic) != FRAME_BYTES * len(ORDINALS):
                raise RuntimeError("wrong dynamic frame count")
            checked = []
            for i, label in enumerate(EXPECTED[mode]):
                literal = render(root, f"text='{escape(label)}':expansion=none", 1)
                if len(literal) != FRAME_BYTES:
                    raise RuntimeError("wrong literal frame count")
                if dynamic[i*FRAME_BYTES:(i+1)*FRAME_BYTES] != literal:
                    raise RuntimeError(f"{mode} ordinal {ORDINALS[i]} did not match {label}")
                checked.append({"frame_ordinal": ORDINALS[i], "literal_label": label,
                                "pixels_match_literal": True})
            by_mode[mode] = checked
        return {"frame_rate": "30000/1001", "start": "zero", "observations": by_mode,
                "ten_minute_label_ordinal_gap": 18000 - 17982}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--font", type=Path, required=True,
                   help="local TrueType font supporting the ASCII labels")
    args = p.parse_args()
    print(json.dumps(replay(args.font), indent=2))
