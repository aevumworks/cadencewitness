"""Native Pillow WebP -> GIF/APNG timing experiment with original silent frames."""
import io,json,hashlib
from animation_delay_receipt import quantize_gif,compare
from gif_playback_receipt import observe as gif_observe

CASES=([17,33,41,59],[16,16,16,16],[10,20,30,40],[24,24,24,24],[1,9,10,11])

def replay():
    from PIL import Image,features,__version__
    colors=((255,0,0),(0,255,0),(0,0,255),(255,255,0))
    originals=[Image.new("RGB",(8,8),c) for c in colors]
    def save(frames,fmt,durations):
        b=io.BytesIO()
        kw={"format":fmt,"save_all":True,"append_images":frames[1:],"duration":durations,"loop":2}
        if fmt=="WEBP":kw["lossless"]=True
        frames[0].save(b,**kw)
        return b.getvalue()
    def decode(data):
        frames=[];times=[];hashes=[]
        with Image.open(io.BytesIO(data)) as im:
            for i in range(im.n_frames):
                im.seek(i);im.load()
                t=im.info.get("duration")
                if isinstance(t,float):
                    if t!=int(t):raise ValueError("nonintegral native delay")
                    t=int(t)
                times.append(t)
                frame=im.convert("RGBA");frames.append(frame);hashes.append(hashlib.sha256(frame.tobytes()).hexdigest())
        return frames,times,hashes
    cases=[]
    for approved in CASES:
        raw=save(originals,"WEBP",approved)
        source,source_times,source_hashes=decode(raw)
        if source_times!=approved:raise ValueError("approved source timings differ")
        routes={}
        try:planned=quantize_gif(approved)
        except ValueError:planned=None
        for name,fmt,requested in [("gif_default","GIF",approved),("apng","PNG",approved)]+([("gif_cumulative","GIF",planned)] if planned else []):
            data=save(source,fmt,requested)
            _,observed,hashes=decode(data)
            if fmt=="GIF":
                independent=gif_observe(data)
                if [r["duration_ms"] for r in independent["frames"]]!=observed or [r["visible_rgba_sha256"] for r in independent["frames"]]!=hashes:
                    raise ValueError("existing GIF playback capture disagrees")
            if source_hashes!=hashes:raise ValueError("decoded opaque frame identity differs")
            routes[name]={"requested_ms":requested,"observed_ms":observed,"pixels_match":True,**compare(approved,observed)}
        if planned is not None and routes["gif_cumulative"]["observed_ms"]!=planned:
            raise ValueError("native GIF differs from quantized schedule")
        cases.append({"approved_ms":approved,"cumulative_available":planned is not None,"routes":routes})
    return {"pillow":__version__,"webp":features.version("webp"),"cases":cases}
if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
