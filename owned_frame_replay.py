"""Compare native deferred writes with owned, verified snapshots."""
from io import BytesIO
import json
from owned_frame_encode import encode,decode,frame_record

CASES=(("TIFF","uint8",None),("TIFF","uint16",None),("TIFF","uint8",3),("TIFF","uint8",4),
       ("APNG","uint8",None),("APNG","uint8",3),("APNG","uint8",4))
def run():
    import numpy as np
    import imageio,imageio.v3 as iio
    from PIL import __version__ as pillow
    rows=[]
    for fmt,dtype,channels in CASES:
        for strided in (False,True):
            shape=(5,14 if strided else 7) if channels is None else (5,14 if strided else 7,channels)
            def frames(expected):
                buffer=np.zeros(shape,dtype=dtype)
                view=buffer[:,::2] if strided else buffer
                for value in (5,10,15):
                    view.fill(value*100 if dtype=="uint16" else value)
                    if channels==4:view[:,:,3]=255
                    expected.append(frame_record(view,fmt));yield view
            expected=[];out=BytesIO()
            with iio.imopen(out,"w",plugin="pillow",extension=".tiff" if fmt=="TIFF" else ".png") as writer:
                for frame in frames(expected):writer.write(frame)
            observed=decode(out.getvalue(),fmt)
            control=[];raw=encode(frames(control),fmt)
            assert control==expected and decode(raw,fmt)==expected
            rows.append({"format":fmt,"dtype":dtype,"channels":channels,"strided":strided,
                        "native_count":len(observed),"native_wrong_positions":[i for i,(x,y) in enumerate(zip(expected,observed)) if x!=y],
                        "native_match":observed==expected,"owned_match":True})
    return {"imageio":imageio.__version__,"numpy":np.__version__,"pillow":pillow,"rows":rows}
if __name__=="__main__":print(json.dumps(run(),indent=2,sort_keys=True))
