"""Read-only exact frame-rate declaration versus an explicit decoded track."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re

_RATE=re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,12})?")
_PAIR=re.compile(r"([0-9]{1,12})(?:/|[ \t]+)([0-9]{1,12})")

def rate(value):
    if type(value) is not str or len(value)>40:raise ValueError("explicit bounded rate string required")
    value=value.strip()
    pair=_PAIR.fullmatch(value)
    if pair:
        if int(pair[2])==0:raise ValueError("zero denominator")
        result=Fraction(int(pair[1]),int(pair[2]))
    elif _RATE.fullmatch(value):result=Fraction(value)
    else:raise ValueError("rate must be decimal or numerator/denominator pair")
    if result<=0:raise ValueError("positive rate required")
    return result

def review(declared,probe,stream_index):
    if not isinstance(probe,dict) or not isinstance(probe.get("streams"),list):raise ValueError("ffprobe streams required")
    streams=[x for x in probe['streams'] if type(x) is dict and x.get('index')==stream_index and x.get('codec_type')=='video']
    if len(streams)!=1:raise ValueError("one explicit video stream required")
    stream=streams[0]
    actual=rate(stream.get('avg_frame_rate'))
    count=stream.get('nb_read_frames')
    if not isinstance(count,str) or not re.fullmatch('[0-9]{1,15}',count):
        raise ValueError("decoded frame count required: ffprobe -count_frames")
    try: nominal=rate(declared)
    except ValueError: nominal=None
    return {"declared_rate":str(nominal) if nominal else None,
            "track_average_rate":str(actual),"decoded_frames":int(count),
            "status": "invalid_declaration" if nominal is None else "match" if nominal==actual else "mismatch"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffprobe_json',type=Path);p.add_argument('--stream-index',type=int,required=True);p.add_argument('--declared-rate',required=True);a=p.parse_args()
    try:
        if a.ffprobe_json.stat().st_size>8_000_000:raise ValueError("probe JSON exceeds budget")
        report=review(a.declared_rate,json.loads(a.ffprobe_json.read_text(encoding='utf8')),a.stream_index)
    except (ValueError,OSError) as e:p.error(str(e))
    print(json.dumps(report));return 0 if report['status']=='match' else 1

if __name__=='__main__':raise SystemExit(main())
