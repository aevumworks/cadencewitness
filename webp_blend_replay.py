"""Native Pillow/libwebp fixture: same encoded subframes, different blend bit."""
import hashlib
import io
import json


R=(255,0,0,255)
B=(0,0,255,255)
T=(0,0,0,0)


def frame_headers(data):
    """Inspect only the tiny authored RIFF fixture's ANMF chunks."""
    if data[:4]!=b"RIFF" or data[8:12]!=b"WEBP" or int.from_bytes(data[4:8],"little")+8!=len(data):
        raise ValueError("unexpected authored RIFF")
    pos=12;frames=[]
    while pos+8<=len(data):
        kind=data[pos:pos+4];size=int.from_bytes(data[pos+4:pos+8],"little")
        start=pos+8;end=start+size
        if end+(size%2)>len(data):raise ValueError("truncated chunk")
        if kind==b"ANMF":
            if size<16:raise ValueError("short frame")
            raw=data[start:end]
            values=[int.from_bytes(raw[i:i+3],"little") for i in range(0,15,3)]
            x,y,w,h,duration=values
            frames.append({"x":2*x,"y":2*y,"width":w+1,"height":h+1,"duration":duration,
                           "flag":raw[15],"flag_index":start+15,"payload":raw[16:]})
        pos=end+(size%2)
    if pos!=len(data) or len(frames)!=2:raise ValueError("expected two authored frames")
    return frames


def with_blend(data,blend):
    frames=frame_headers(data)
    edited=bytearray(data);idx=frames[1]["flag_index"]
    edited[idx]=(edited[idx]&~2)|(0 if blend else 2)
    return bytes(edited)


def decode_tile(payload):
    from PIL import Image
    # The authored lossless frame holds one VP8L chunk. Rewrap its exact
    # encoded bytes as a standalone RIFF image for independent tile access.
    if payload[:4]!=b"VP8L":
        raise ValueError("unexpected authored frame compression")
    still=b"RIFF"+(len(payload)+4).to_bytes(4,"little")+b"WEBP"+payload
    with Image.open(io.BytesIO(still)) as image, image.convert("RGBA") as rgba:
        return [list(p) for p in rgba.get_flattened_data()]


def observe(data):
    from PIL import Image
    meta=frame_headers(data)
    fields=[]
    for frame in meta:
        fields.append({k:v for k,v in frame.items() if k not in ("payload","flag_index")})
        fields[-1]["payload_sha256"]=hashlib.sha256(frame["payload"]).hexdigest()
        fields[-1]["tile_rgba"]=decode_tile(frame["payload"])
    sequence=[]
    with Image.open(io.BytesIO(data)) as image:
        loop=image.info["loop"]
        size=list(image.size)
        for i in range(image.n_frames):
            image.seek(i);image.load()
            with image.convert("RGBA") as rgba:
                sequence.append({"timestamp":image.info["timestamp"],
                                 "duration":image.info["duration"],
                                 "rgba":[list(p) for p in rgba.get_flattened_data()]})
    return {"size":size,"loop":loop,"frames":fields,"playback":sequence}


def fixtures():
    from PIL import Image
    rows={}
    for kind in ("transparent","opaque"):
        with Image.new("RGBA",(4,2),R) as first, first.copy() as second:
            second.paste(B,(2,0,4,2))
            if kind=="transparent":
                second.putpixel((2,0),T);second.putpixel((3,1),T)
            buffer=io.BytesIO()
            first.save(buffer,format="WEBP",save_all=True,append_images=[second],
                       duration=[40,70],loop=2,lossless=True,minimize_size=True,
                       background=(0,0,0,0))
        data=buffer.getvalue()
        blend,replace=with_blend(data,True),with_blend(data,False)
        difference=[i for i,(a,b) in enumerate(zip(blend,replace)) if a!=b]
        if len(blend)!=len(replace) or difference!=[frame_headers(data)[1]["flag_index"]]:
            raise ValueError("expected only one frame-header flag difference")
        rows[kind]={"blend":blend,"replace":replace}
    return rows


def replay():
    from PIL import features,__version__
    rows={kind:{"only_blend_flag_changed":True,
                **{name:observe(data) for name,data in variants.items()}}
          for kind,variants in fixtures().items()}
    return {"pillow":__version__,"libwebp":features.version("webp"),"cases":rows}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
