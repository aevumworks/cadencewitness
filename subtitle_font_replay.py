"""Native libass font availability replay with the same silent subtitle and input."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from xml.sax.saxutils import escape

ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 384
PlayResY: 192
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,36,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,2,10,10,18,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,Ready 建筑测试
"""
WIDTH,HEIGHT=384,192

def sha(data):
    return hashlib.sha256(data).hexdigest()


def render(ffmpeg,root,name,fonts):
    directory=root/name;directory.mkdir()
    fontdir=directory/"fonts";fontdir.mkdir()
    for i,path in enumerate(fonts):
        path=Path(path)
        if not path.is_file():raise ValueError("required local font unavailable")
        shutil.copyfile(path,fontdir/(str(i)+path.suffix))
    cache=directory/"cache";cache.mkdir()
    config=directory/"fonts.conf"
    config.write_text(f'<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd"><fontconfig><dir>{escape(str(fontdir))}</dir><cachedir>{escape(str(cache))}</cachedir></fontconfig>',encoding="utf-8")
    env={**os.environ,"FONTCONFIG_FILE":str(config),"FONTCONFIG_PATH":str(directory),"XDG_CACHE_HOME":str(cache)}
    proc=subprocess.run([ffmpeg,"-hide_banner","-loglevel","verbose","-f","lavfi","-i",
                         f"color=black:s={WIDTH}x{HEIGHT}:r=1:d=1","-vf","ass=caption.ass",
                         "-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","-"],cwd=root,
                         env=env,capture_output=True,timeout=30)
    if proc.returncode or len(proc.stdout)!=WIDTH*HEIGHT*3:
        raise RuntimeError("native render failed: "+proc.stderr.decode(errors="replace")[-1200:])
    logs=proc.stderr.decode(errors="replace").splitlines()
    return proc.stdout,{"sha256":sha(proc.stdout),"font_selection":[l.split("] ",1)[-1].replace(str(directory),"<render-dir>") for l in logs if "fontselect:" in l],
                        "unresolved_glyph_lines":sum("failed to find any fallback with glyph" in l for l in logs)}


def replay(latin,cjk,ffmpeg="ffmpeg"):
    with tempfile.TemporaryDirectory(prefix="cadence-font-") as td:
        root=Path(td);(root/"caption.ass").write_text(ASS,encoding="utf-8")
        present,a=render(ffmpeg,root,"with-cjk",[latin,cjk])
        missing,b=render(ffmpeg,root,"without-cjk",[latin])
        repeat,c=render(ffmpeg,root,"repeat-with-cjk",[latin,cjk])
        if present!=repeat or present==missing or a["unresolved_glyph_lines"]!=0 or b["unresolved_glyph_lines"]<1:
            raise RuntimeError("fixture did not separate missing font from repeated control")
        pixels=sum(present[i:i+3]!=missing[i:i+3] for i in range(0,len(present),3))
        return {"ffmpeg":subprocess.check_output([ffmpeg,"-version"],text=True).splitlines()[0],
                "subtitle_sha256":sha(ASS.encode()),"latin_font_sha256":sha(Path(latin).read_bytes()),
                "cjk_font_sha256":sha(Path(cjk).read_bytes()),"width":WIDTH,"height":HEIGHT,
                "with_cjk":a,"without_cjk":b,"repeat_control_sha256":c["sha256"],
                "different_pixels":pixels,"same_font_control_matches":True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--latin",type=Path,required=True);p.add_argument("--cjk",type=Path,required=True)
    p.add_argument("--ffmpeg",default="ffmpeg");a=p.parse_args()
    print(json.dumps(replay(a.latin,a.cjk,a.ffmpeg),indent=2))


if __name__=="__main__":
    main()
