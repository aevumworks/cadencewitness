"""Read-only positive-duration and ordered-start check for simple SRT/WebVTT."""
import argparse,json,re
from pathlib import Path
LIMIT=4*1024*1024

def stamp(value,ext):
    pattern=(r"(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})" if ext=="srt"
             else r"(?:(\d{2,}):)?([0-5]\d):([0-5]\d)\.(\d{3})")
    m=re.fullmatch(pattern,value,flags=re.ASCII)
    if not m:raise ValueError("unsupported timestamp")
    h,mi,s,ms=m.groups()
    return ((int(h or 0)*60+int(mi))*60+int(s))*1000+int(ms)

def review(raw,ext):
    if type(raw) is not bytes or not 0<len(raw)<=LIMIT or ext not in ("srt","vtt"):
        raise ValueError("bounded SRT/VTT required")
    text=raw.decode("utf-8-sig").replace("\r\n","\n").replace("\r","\n").strip("\n")
    blocks=re.split(r"\n\n+",text)
    if ext=="vtt":
        if not blocks or blocks.pop(0)!="WEBVTT":raise ValueError("simple WEBVTT signature required")
    if not 1<=len(blocks)<=10000:raise ValueError("bounded nonempty cue roster required")
    backwards=[];zero=[];regressed=[];overlap=[]
    previous=None;prior_end=None
    for i,block in enumerate(blocks,1):
        lines=block.split("\n")
        if ext=="srt":
            if not lines or not re.fullmatch(r"[0-9]+",lines.pop(0)):raise ValueError("SRT cue number")
        elif lines and " --> " not in lines[0]:
            if lines[0].startswith(("NOTE","STYLE","REGION")):raise ValueError("unsupported VTT block")
            lines.pop(0)
        if len(lines)<2 or not any(x.strip() for x in lines[1:]):raise ValueError("cue text required")
        m=re.fullmatch(r"(\S+)[ \t]+-->[ \t]+(\S+)",lines[0])
        if not m:raise ValueError("simple cue timing required")
        s,e=(stamp(x,ext) for x in m.groups())
        if e<s:backwards.append(i)
        elif s==e:zero.append(i)
        if previous is not None and s<previous:regressed.append(i)
        if e>s and prior_end is not None and s<prior_end:overlap.append(i)
        previous=s
        if e>s:prior_end=e if prior_end is None else max(prior_end,e)
    return dict(matched=not(backwards or zero or regressed),cue_count=len(blocks),
                backwards=backwards,zero_duration=zero,regressed_start=regressed,
                overlap_with_prior=overlap,scope="simple_timeline_positive_duration_ordered_starts")

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("file",type=Path);a=p.parse_args()
    try:
        with a.file.open("rb") as f:raw=f.read(LIMIT+1)
        r=review(raw,a.file.suffix.lower().removeprefix("."))
    except (OSError,ValueError,UnicodeError,OverflowError):p.exit(2,"subtitle timeline unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
