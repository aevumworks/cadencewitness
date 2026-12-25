from pathlib import Path
import hashlib
import json
import subprocess
import tempfile

def run(*args):
    return subprocess.check_output(args)

def pcm(path, ordinal=None):
    mapping=[] if ordinal is None else ["-map", f"0:a:{ordinal}"]
    b=run("ffmpeg","-v","error","-i",str(path),*mapping,"-vn","-c:a","pcm_s16le","-f","s16le","-")
    assert len(b)==96000, len(b)
    return hashlib.sha256(b).hexdigest()

def probe(path):
    return json.loads(run("ffprobe","-v","error","-select_streams","a","-show_entries",
          "stream=index,codec_name,sample_rate,channels:stream_tags=language:stream_disposition=default",
          "-of","json",str(path)))["streams"]

def receipt(approved,path):
    streams=probe(path)
    hashes=[pcm(path,i) for i in range(len(streams))]
    assigned=[[i for i,x in enumerate(hashes) if x==h] for h in approved]
    if len(hashes)!=len(approved) or any(len(x)!=1 for x in assigned) or len(set(x[0] for x in assigned))!=len(approved):
        return "unverified", [], "ambiguous"
    rows=[(streams[i[0]].get("tags",{}).get("language"),streams[i[0]]["disposition"]["default"]) for i in assigned]
    status="matches" if rows==[("eng",1),("jpn",0)] else "differs"
    auto=pcm(path)
    selected=[i for i,h in enumerate(approved) if h==auto]
    return status,[i[0] for i in assigned],selected

def main():
    with tempfile.TemporaryDirectory() as t:
        d=Path(t); src=d/"reference.mka"
        run("ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:duration=1:sample_rate=48000",
            "-f","lavfi","-i","sine=frequency=880:duration=1:sample_rate=48000",
            "-map","0:a","-map","1:a","-c:a","flac","-metadata:s:a:0","language=eng","-metadata:s:a:1","language=jpn",
            "-disposition:a:0","default","-disposition:a:1","0",str(src))
        approved=[pcm(src,i) for i in (0,1)]
        cases=[
            ("unchanged",[0,1],["eng","jpn"],[1,0],("matches",[0,1],[0])),
            ("reordered",[1,0],["jpn","eng"],[0,1],("matches",[1,0],[0])),
            ("default_flipped",[0,1],["eng","jpn"],[0,1],("differs",[0,1],[1])),
            ("language_flipped",[0,1],["jpn","eng"],[1,0],("differs",[0,1],[0])),
            ("duplicate",[0,0],["eng","jpn"],[1,0],("unverified",[],"ambiguous")),
        ]
        for name,order,labels,flags,expected in cases:
            out=d/(name+".mka")
            cmd=["ffmpeg","-v","error","-i",str(src)]
            for j in order:cmd+=["-map",f"0:a:{j}"]
            cmd+=["-c","copy","-default_mode","passthrough"]
            for j,(lang,flag) in enumerate(zip(labels,flags)):
                cmd += [f"-metadata:s:a:{j}",f"language={lang}",f"-disposition:a:{j}","default" if flag else "0"]
            run(*cmd,str(out))
            result=receipt(approved,out)
            assert result==expected,(name,result,expected)
            print(json.dumps({"case":name,"receipt":result[0],"matched_ordinals":result[1],"ffmpeg_auto_selected_approved_identity":result[2]}))
if __name__=="__main__":main()
