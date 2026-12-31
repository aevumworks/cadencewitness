from io import BytesIO
import json
from checked_animation_encode import encode_checked,validate
from PIL import Image, __version__


def replay():
    rows=[]
    for fmt,opts in [('GIF',['duration','disposal']),('PNG',['duration','disposal','blend']),('WEBP',['duration']),('AVIF',['duration']),('PNG',['duration','disposal','blend'])]:
        poster=fmt=="PNG" and any(x["format"]=="PNG" for x in rows)
        # Only the second PNG block has a poster; capture its two timed frames.
        timed=2 if poster else 3
        for opt in opts:
            for n in range(timed+2):
                frames=[Image.new("RGBA",(8,8),(i*55,40+i*10,210-i*25,255)) for i in range(3)]
                values=([100,120,140,160] if opt=="duration" else [0,1,0,1])[:n]
                kw={"duration":[100,120,140][:timed]}
                kw[opt]=values
                if poster:
                    kw["default_image"]=True
                out=BytesIO();error=None
                try:
                    frames[0].save(out,fmt,save_all=True,append_images=frames[1:],loop=0,**kw)
                except Exception as exc:
                    error=type(exc).__name__
                rejected=False
                try:
                    got=encode_checked(frames,fmt,**kw)
                except ValueError:
                    rejected=True
                if rejected!=(n!=timed):
                    raise AssertionError("preflight cardinality or decoded timeline mismatch")
                rows.append({"format":fmt,"poster":poster,"option":opt,"length":n,
                             "native_error":error,"native_partial":error is not None and bool(out.getvalue()),
                             "preflight_rejected":rejected})
    same=[Image.new("RGBA",(8,8),(12,34,56,255)) for _ in range(3)]
    try:
        encode_checked(same,"GIF",[100,120,140])
    except ValueError:
        merged_refused=True
    else:
        raise AssertionError("coalesced frame roster accepted")
    return {"pillow":__version__,"cases":rows,"coalesced_gif_refused":merged_refused}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True))
