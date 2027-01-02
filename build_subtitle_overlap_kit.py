"""Build the small standalone subtitle occupancy demonstration."""
import hashlib
import io
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parent


def build():
    demo=ROOT/"subtitle-overlap-demo"
    files={p.name:p.read_bytes() for p in demo.glob("*.srt")}
    pin=hashlib.sha256(files["approved.srt"]).hexdigest()
    cmd=f"python -I -S subtitle_overlap_receipt.py approved.srt"
    tail=f" --source-sha256 {pin}"
    readme=f"""# Subtitle overlap delivery check

This demonstration includes original fictional plain-text SRT and actual
decoded SRT after two FFmpeg 7.1.6 MP4 mov_text conversions. The videos were
silent black test clips and are not included. Python 3.10+ only; no FFmpeg
dependency to run these captured examples. Run from the extracted folder.

1. Original unprojected conversion loses one simultaneous line for 1000 ms
   (exit 1):

   {cmd} raw-decoded.srt{tail}

2. Explicit ordered line-stack conversion preserved the approved intervals
   (exit 0):

   {cmd} stack-decoded.srt{tail}

3. Produce a new projected SRT using the explicitly approved line-stack policy
   (exit 0):

   {cmd} new-projected.srt{tail} --project

4. Independently check it and try repeating step 3 (exit 0 and 2 respectively):

   {cmd} new-projected.srt{tail}

The repeat will refuse to overwrite. This checks only a bounded plain-text
single-track ordered line stack, not captions with styles, repeated
source lines, speaker positions, speech synchronization or actual player
rendering. Re-run FFmpeg if you need evidence for your own muxer/version.
Use an independently approved source SHA-256, not a digest of a file you
have not validated. Controlled paths and same-filesystem hard links required
for the producer; the reviewer is read-only. No account, model, API, audio
or protected music is involved.
"""
    files["README.md"]=readme.encode()
    files["LICENSE"]=(ROOT/"LICENSE").read_bytes()
    files["subtitle_overlap_receipt.py"]=(ROOT/"subtitle_overlap_receipt.py").read_bytes()
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.create_system=3;info.external_attr=0o100644<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data,compresslevel=9)
    return stream.getvalue()


if __name__=="__main__":
    with Path(sys.argv[1]).open("xb") as f:
        f.write(build())
