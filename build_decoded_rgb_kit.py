"""Build small RGB receipt kit, including optional trusted FFmpeg restoration trial."""
import hashlib
import io
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parent


def build():
    demo=ROOT/"decoded-rgb-demo"
    files={p.name:p.read_bytes() for p in demo.iterdir() if p.is_file()}
    src=hashlib.sha256(files["approved.rgb"]).hexdigest()
    plan=hashlib.sha256(files["approved-plan.json"]).hexdigest()
    tail=f" --width 32 --height 16 --tolerance 3 --source-sha256 {src}"
    cmd="python -I -S decoded_rgb_receipt.py approved.rgb"
    readme=f"""# Preview the color-declaration failure and verify it

Fictional eight-tile RGB reference, actual FFmpeg 7.1.6 decoded wrong/corrected
RGB24 data, and nearest-neighbor PNG previews of those raw buffers. PNGs
are not a measured display or general color calibration. Open approved.png,
wrong.png and restored.png in a viewer to see the actual sample difference.

Python 3.10+ only, no FFmpeg needed for the two captured raw RGB receipts.
Run from the extracted directory:

    {cmd} wrong.rgb{tail}
    {cmd} restored.rgb{tail}

Expected exits 1 and 0. Width/height and tolerance are explicit source
contract fields; not a general color recommendation.

Optional native stage (requires trusted local FFmpeg and ffprobe on PATH):

    python -S decoded_rgb_stage.py approved-plan.json candidate.mkv approved.rgb new.mkv --plan-sha256 {plan}

Expected exit 0, and exit 2 if repeated (no overwrite). candidate.mkv is a
silent fictional single-frame FFV1 Matroska with a deliberately wrong
matrix/range declaration. The approved plan binds source, independent RGB,
native YUV, dimensions and intended tags. This does not infer correct
tags from pixels; it verifies an already known declaration on a single
video-only FFV1/yuv444p frame and packet, not general video repair.
Use controlled paths with hard-link support. Inputs are not modified.
"""
    files["README.md"]=readme.encode()
    files["LICENSE"]=(ROOT/"LICENSE").read_bytes()
    for name in ("decoded_rgb_receipt.py","decoded_rgb_stage.py"):
        files[name]=(ROOT/name).read_bytes()
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.create_system=3;info.external_attr=0o100644<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,raw,compresslevel=9)
    return stream.getvalue()


if __name__=="__main__":
    with Path(sys.argv[1]).open("xb") as f:
        f.write(build())
