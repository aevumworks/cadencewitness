"""Compare selected trusted lossless video/audio source streams with a single-track AV delivery."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
import audio_role_receipt as audio
import video_role_receipt as video
def digest(path):
    path=Path(path)
    if not path.is_file() or not 0<path.stat().st_size<=128*1024*1024:raise ValueError("bounded trusted media required")
    h=hashlib.sha256()
    n=0
    with path.open("rb") as f:
        while block:=f.read(1024*1024):
            n+=len(block)
            if n>128*1024*1024:raise ValueError("byte budget")
            h.update(block)
    return h.hexdigest()
def stream_counts(path):
    raw=subprocess.check_output(["ffprobe","-v","error","-protocol_whitelist","file",
        "-show_entries","stream=codec_type","-of","json",str(path.resolve())],timeout=30)
    streams=json.loads(raw)["streams"]
    if not isinstance(streams,list) or len(streams)>32:raise ValueError("bounded stream roster")
    return tuple(sum(s.get("codec_type")==kind for s in streams) for kind in ("video","audio"))

def review(video_source,audio_source,delivery,video_ordinal,audio_ordinal,video_pin,audio_pin):
    sources=(Path(video_source),Path(audio_source));delivery=Path(delivery)
    pins=(video_pin,audio_pin)
    if any(type(p) is not str or not re.fullmatch(r"[0-9a-f]{64}",p) for p in pins) or tuple(digest(p) for p in sources)!=pins:raise ValueError("approved source pins")
    delivered_pin=digest(delivery)
    vrows=video.probe(sources[0]);arows=audio.probe(sources[1])
    if type(video_ordinal) is not int or type(audio_ordinal) is not int or not 0<=video_ordinal<len(vrows) or not 0<=audio_ordinal<len(arows):raise ValueError("approved stream ordinal")
    want_video=video.frame_identity(sources[0],video_ordinal);want_audio=audio.identity(sources[1],audio_ordinal,arows[audio_ordinal])
    nv,na=stream_counts(delivery)
    video_match=nv==1 and len(video.probe(delivery))==1 and video.frame_identity(delivery,0)==want_video
    audio_match=na==1 and audio.identity(delivery,0,audio.probe(delivery)[0])==want_audio
    if tuple(digest(p) for p in sources)!=pins or digest(delivery)!=delivered_pin:raise ValueError("media changed during observation")
    return {"matched":video_match and audio_match,"video_match":video_match,"audio_match":audio_match,"video_streams":nv,"audio_streams":na,"delivery_sha256":delivered_pin,"scope":"selected decoded FFV1 frames and FLAC PCM samples; no timing, orientation, metadata, or player-equivalence assertion"}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("video_source","audio_source","delivery"):p.add_argument(arg,type=Path)
    for arg in ("video","audio"):
        p.add_argument("--"+arg+"-ordinal",required=True,type=int);p.add_argument("--require-"+arg+"-sha256",required=True)
    a=p.parse_args()
    try:r=review(a.video_source,a.audio_source,a.delivery,a.video_ordinal,a.audio_ordinal,a.require_video_sha256,a.require_audio_sha256)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,subprocess.SubprocessError):p.exit(2,"AV source evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
