"""Convert selected saved word intervals to a single-line ASS highlight track."""
import argparse
import json
from pathlib import Path
import re

from gemini_word_annotations import ledger,pairs,LIMIT


def centiseconds(ns):
    if type(ns) is not int or ns<0:raise ValueError("nonnegative nanoseconds required")
    return (ns+5_000_000)//10_000_000


def stamp(cs):
    hours,rem=divmod(cs,360000)
    if hours>999:raise ValueError("ASS hour range exceeded")
    mins,rem=divmod(rem,6000);seconds,rem=divmod(rem,100)
    return f"{hours}:{mins:02}:{seconds:02}.{rem:02}"


def convert(raw,pin,step,content,font="DejaVu Sans",size=36):
    if type(step) is not int or step<0 or type(content) is not int or content<0:
        raise ValueError("explicit block coordinates required")
    if type(font) is not str or not re.fullmatch(r"[A-Za-z0-9 _-]{1,64}",font):raise ValueError("plain font name required")
    if type(size) is not int or not 8<=size<=100:raise ValueError("bounded font size required")
    result=ledger(raw,pin)
    words=[w for w in result["words"] if (w["step"],w["content"])==(step,content)]
    if not words or len(words)>256:raise ValueError("bounded annotated block required")
    text=json.loads(raw,object_pairs_hook=pairs)["steps"][step]["content"][content]["text"]
    if not text or len(text.encode("utf-8"))>512 or any(ch in "{}\\" or ord(ch)<32 or ord(ch)==127 for ch in text):
        raise ValueError("plain single-line ASS text required")
    b=text.encode("utf-8")
    events=[]
    previous_end=None;previous_ns=None;previous_right=0
    for w in words:
        s,e=centiseconds(w["start_ns"]),centiseconds(w["end_ns"])
        left,right=w["start_index"],w["end_index"]
        if left is None or right is None or not previous_right<=left<right<=len(b):
            raise ValueError("ordered nonempty UTF-8 spans required")
        if s>=e or previous_ns is not None and w["start_ns"]<previous_ns or previous_end is not None and s<previous_end:
            raise ValueError("overlapping or collapsed word interval")
        if previous_end is not None and previous_end<s:events.append((previous_end,s,text))
        prefix=b[:left].decode();word=b[left:right].decode();suffix=b[right:].decode()
        highlight=prefix+r"{\c&H00FFFF&}"+word+r"{\c&HFFFFFF&}"+suffix
        events.append((s,e,highlight))
        previous_end=e;previous_ns=w["end_ns"];previous_right=right
    header=("[Script Info]\nScriptType: v4.00+\nPlayResX: 640\nPlayResY: 360\nScaledBorderAndShadow: yes\n"
      "\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
      f"Style: Default,{font},{size},&H00FFFFFF,&H0000FFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,20,20,20,1\n"
      "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    return header+"".join(f"Dialogue: 0,{stamp(s)},{stamp(e)},Default,,0,0,0,,{text}\n" for s,e,text in events)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("--require-source-sha256",required=True)
    p.add_argument("--step",type=int,required=True);p.add_argument("--content",type=int,required=True)
    p.add_argument("--font",default="DejaVu Sans");p.add_argument("--font-size",type=int,default=36)
    a=p.parse_args()
    try:
        with a.source.open("rb") as f:ass=convert(f.read(LIMIT+1),a.require_source_sha256,a.step,a.content,a.font,a.font_size)
    except (OSError,ValueError,TypeError,UnicodeError,KeyError,IndexError,RecursionError,OverflowError):
        p.exit(2,"word highlight evidence unavailable\n")
    print(ass,end="")
    return 0

if __name__=="__main__":raise SystemExit(main())
