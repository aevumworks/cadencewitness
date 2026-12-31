"""Check an exclusive MOV/MP4 presentation limit using exact track/frame clocks.

Scope: one enabled video, optional PCM or bounded AAC-LC audio, unit-rate
tracks with limited edits. No arbitrary editing/fragmentation.
"""
import argparse,json,re,struct,subprocess
from fractions import Fraction
from pathlib import Path

LIMIT=128*1024*1024
def boxes(raw):
    pos=0;count=0
    while pos<len(raw):
        count+=1
        if count>10000 or len(raw)-pos<8:raise ValueError("bounded complete boxes required")
        size,kind=struct.unpack_from(">I4s",raw,pos);header=8
        if size==1:
            if len(raw)-pos<16:raise ValueError("extended header")
            size=struct.unpack_from(">Q",raw,pos+8)[0];header=16
        elif size==0:size=len(raw)-pos
        if size<header or size>len(raw)-pos:raise ValueError("invalid box extent")
        yield kind,raw[pos+header:pos+size];pos+=size

def one(items,kind):
    result=[b for k,b in items if k==kind]
    if len(result)!=1:raise ValueError("one required movie box")
    return result[0]

def clock(raw):
    if raw[0]==0:
        scale,duration=struct.unpack_from(">II",raw,12)
    elif raw[0]==1:
        scale,duration=struct.unpack_from(">IQ",raw,20)
    else:raise ValueError("unsupported clock version")
    if not scale or not duration:raise ValueError("positive clock required")
    return scale,duration

def edit(raw):
    if len(raw)<8 or raw[:4] not in (b"\0\0\0\0",b"\1\0\0\0"):raise ValueError("unit edit list header")
    count=struct.unpack_from(">I",raw,4)[0];fmt=">Iihh" if raw[0]==0 else ">Qqhh"
    if count not in (1,2) or len(raw)!=8+count*struct.calcsize(fmt):raise ValueError("limited edit list required")
    rows=list(struct.iter_unpack(fmt,raw[8:]))
    if any(not d or (i,f)!=(1,0) for d,m,i,f in rows):raise ValueError("unit-rate positive edits")
    if count==1 and rows[0][1]>=0:return 0,rows[0][0],rows[0][1]
    if count==2 and rows[0][1]==-1 and rows[1][1]==0:return rows[0][0],rows[1][0],0
    raise ValueError("only optional leading empty edit")

def headers(raw):
    if not 8<=len(raw)<=LIMIT:raise ValueError("file byte budget")
    top=list(boxes(raw))
    if any(k in (b"moof",b"mfra") for k,b in top) or not any(k==b"mdat" for k,b in top):
        raise ValueError("ordinary unfragmented movie required")
    moov=list(boxes(one(top,b"moov")));scale,span=clock(one(moov,b"mvhd"))
    tracks={}
    for kind,blob in moov:
        if kind!=b"trak":continue
        t=list(boxes(blob));h=one(t,b"tkhd")
        flags=int.from_bytes(h[1:4],"big")
        if not flags&1:raise ValueError("disabled tracks outside scope")
        if h[0]==0:idx=struct.unpack_from(">I",h,12)[0];duration=struct.unpack_from(">I",h,20)[0]
        elif h[0]==1:idx=struct.unpack_from(">I",h,20)[0];duration=struct.unpack_from(">Q",h,28)[0]
        else:raise ValueError("track version")
        md=list(boxes(one(t,b"mdia")));media_scale,media_duration=clock(one(md,b"mdhd"))
        handler=one(md,b"hdlr")[8:12]
        if handler not in (b"vide",b"soun") or not idx or idx in tracks:raise ValueError("enabled A/V track IDs only")
        leading,active,media_start=edit(one(list(boxes(one(t,b"edts"))),b"elst"))
        if duration!=leading+active or Fraction(active,scale)+Fraction(media_start,media_scale)!=Fraction(media_duration,media_scale):
            raise ValueError("track duration/edit/media clock disagreement")
        tracks[idx]={"kind":"video" if handler==b"vide" else "audio","start":Fraction(leading,scale),"end":Fraction(duration,scale),"media_start":media_start,"media_scale":media_scale}
    kinds=[v["kind"] for v in tracks.values()]
    if kinds.count("video")!=1 or kinds.count("audio")>1 or Fraction(span,scale)!=max(v["end"] for v in tracks.values()):
        raise ValueError("movie and selected track span disagreement")
    return Fraction(span,scale),tracks

def aac_packets(packets,i,track,rate,base):
    """Require one corroborated 1024-sample priming packet and exact durations."""
    if base!=Fraction(1,rate) or track.get("media_start")!=1024 or track.get("media_scale")!=rate or track["start"]!=0:
        raise ValueError("limited AAC priming edit required")
    rows=[p for p in packets if p["stream_index"]==i]
    if not 2<=len(rows)<=16001:raise ValueError("bounded AAC packet roster")
    head=rows[0]
    side=[x for x in head.get("side_data_list",[]) if x.get("side_data_type")=="Skip Samples"]
    if head.get("pts")!=-1024 or head.get("duration")!=1024 or len(side)!=1 or side[0].get("skip_samples")!=1024 or side[0].get("discard_padding")!=0:
        raise ValueError("AAC priming packet not corroborated")
    active=rows[1:];at=0;intervals=[]
    for j,p in enumerate(active):
        d=p.get("duration")
        if p.get("pts")!=at or type(d) is not int or not 1<=d<=1024 or (j<len(active)-1 and d!=1024):
            raise ValueError("AAC packet duration roster")
        if any(x.get("side_data_type")=="Skip Samples" for x in p.get("side_data_list",[])):
            raise ValueError("additional AAC trimming outside scope")
        intervals.append((Fraction(at,rate),Fraction(at+d,rate)));at+=d
    if Fraction(at,rate)!=track["end"]:raise ValueError("AAC packet and edit end disagree")
    return intervals

def assess(header,streams,frames,cap,packets=()):
    span,tracks=header;by_index={};rows={};aac={}
    for s in streams:
        i=s["index"];tid=int(s["id"],0);kind=s["codec_type"];base=Fraction(s["time_base"])
        if type(i) is not int or i in by_index or tid not in tracks or kind!=tracks[tid]["kind"] or base<=0:raise ValueError("stream/track identity")
        if kind=="audio":
            rate=int(s["sample_rate"])
            if rate<=0:raise ValueError("positive audio rate")
            if s.get("codec_name")=="aac" and s.get("profile")=="LC":
                aac[i]=aac_packets(packets,i,tracks[tid],rate,base)
            elif s.get("codec_name")!="pcm_s16le" or tracks[tid].get("media_start",0)!=0:
                raise ValueError("PCM16 or corroborated AAC-LC only")
        elif tracks[tid].get("media_start",0)!=0:raise ValueError("video trimming outside scope")
        by_index[i]=(tid,kind,base,int(s["sample_rate"]) if kind=="audio" else None);rows[i]=[]
    if len(by_index)!=len(tracks) or set(v[0] for v in by_index.values())!=set(tracks):raise ValueError("incomplete track roster")
    if not 1<=len(frames)<=16000:raise ValueError("decoded frame budget")
    for f in frames:
        i=f["stream_index"];tid,kind,base,rate=by_index[i]
        pts=f["pts"];duration=f.get("duration",f.get("pkt_duration"))
        if type(pts) is not int or type(duration) is not int or duration<=0:raise ValueError("integer decoded frame clock required")
        start=pts*base;length=duration*base
        if kind=="audio":
            n=f.get("nb_samples")
            if type(n) is not int or n<=0:raise ValueError("positive decoded sample count")
            if i in aac:
                if n not in (1024,length*rate):raise ValueError("AAC decoded sample count outside scope")
            elif length!=Fraction(n,rate):raise ValueError("audio sample/clock disagreement")
        rows[i].append((start,start+length,f.get("nb_samples",0)))
    report=[];agreement=True
    for i,(tid,kind,base,rate) in by_index.items():
        r=sorted(rows[i]);t=tracks[tid]
        if not r:raise ValueError("missing decoded frame evidence")
        consistent=r[0][0]==t["start"] and r[-1][1]==t["end"] and all(a[1]==b[0] for a,b in zip(r,r[1:]))
        if i in aac:consistent=consistent and [(v[0],v[1]) for v in r]==aac[i]
        agreement=agreement and consistent
        report.append({"track_id":tid,"kind":kind,"first_start":str(r[0][0]),"final_start":str(r[-1][0]),"end":str(r[-1][1]),
                       "edited_start":str(t["start"]),"edited_end":str(t["end"]),"consistent":consistent,
                       "decoded_frames":len(r),"decoded_samples":sum(x[2] for x in r) if kind=="audio" else None})
        if i in aac:
            presented=int((t["end"]-t["start"])*rate)
            report[-1].update({"presented_samples":presented,
                "discarded_tail_samples":sum(x[2] for x in r)-presented,
                "priming_samples":1024})
    return {"under_limit":span<cap if agreement else None,"header_under_limit":span<cap,"consistent":agreement,"exclusive_limit":str(cap),"movie_end":str(span),"tracks":report,"scope":"edited_av_clock_and_decoded_frame_end"}

def review(path,cap):
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,9})?",cap) or Fraction(cap)<=0:raise ValueError("positive decimal exclusive cap")
    path=Path(path);before=path.stat();
    with path.open("rb") as f:raw=f.read(LIMIT+1)
    h=headers(raw)
    q=subprocess.run(["ffprobe","-v","error","-show_frames","-show_streams","-show_format","-show_entries",
        "stream=index,id,codec_type,codec_name,profile,time_base,sample_rate:frame=stream_index,pts,duration,pkt_duration,nb_samples:format=duration","-of","json",str(Path(path).resolve())],
        capture_output=True,check=True,timeout=60)
    if len(q.stdout)>8*1024*1024:raise ValueError("probe output budget")
    d=json.loads(q.stdout);packets=()
    if any(s.get("codec_name")=="aac" for s in d["streams"]):
        q2=subprocess.run(["ffprobe","-v","error","-select_streams","a","-show_packets","-show_entries",
             "packet=stream_index,pts,duration:packet_side_data=side_data_type,skip_samples,discard_padding","-of","json",str(path.resolve())],
             capture_output=True,check=True,timeout=60)
        if len(q2.stdout)>8*1024*1024:raise ValueError("AAC packet evidence budget")
        packets=json.loads(q2.stdout)["packets"]
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ValueError("movie changed during review")
    r=assess(h,d["streams"],d["frames"],Fraction(cap),packets);r["probe_format_duration_decimal"]=d.get("format",{}).get("duration")
    return r

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("movie",type=Path);p.add_argument("--exclusive-limit-seconds",required=True);a=p.parse_args()
    try:r=review(a.movie,a.exclusive_limit_seconds)
    except (OSError,ValueError,KeyError,TypeError,IndexError,struct.error,ZeroDivisionError,subprocess.SubprocessError):p.exit(2,"edited presentation duration unavailable\n")
    print(json.dumps(r,sort_keys=True));return 2 if r["under_limit"] is None else int(not r["under_limit"])
if __name__=="__main__":raise SystemExit(main())
