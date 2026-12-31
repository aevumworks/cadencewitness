"""Own each incremental image before the producer reuses its buffer."""
import hashlib
from io import BytesIO

MAX_PIXELS_BYTES=32*1024*1024
MAX_FRAMES=512

def frame_record(frame,fmt):
    import numpy as np
    if not isinstance(frame,np.ndarray):
        raise ValueError("NumPy frame required")
    if frame.dtype==np.dtype("uint16"):
        if fmt!="TIFF" or frame.ndim!=2:raise ValueError("uint16 TIFF grayscale only")
    elif frame.dtype!=np.dtype("uint8"):
        raise ValueError("uint8 or uint16 TIFF grayscale required")
    if (frame.ndim not in (2,3) or (frame.ndim==3 and frame.shape[-1] not in (3,4))
            or not frame.size or frame.nbytes>MAX_PIXELS_BYTES):
        raise ValueError("bounded grayscale/RGB/RGBA frame required")
    return {"shape":list(frame.shape),"dtype":str(frame.dtype),
            "sha256":hashlib.sha256(frame.tobytes(order="C")).hexdigest()}

def decode(raw,fmt):
    import numpy as np
    from PIL import Image,ImageSequence
    if len(raw)>MAX_PIXELS_BYTES*2:raise ValueError("encoded byte budget")
    result=[];total=0
    with Image.open(BytesIO(raw)) as im:
        if im.n_frames>MAX_FRAMES:raise ValueError("frame count budget")
        for page in ImageSequence.Iterator(im):
            a=np.asarray(page);total+=a.nbytes
            if total>MAX_PIXELS_BYTES:raise ValueError("decoded budget")
            result.append(frame_record(a,fmt))
    return result

def encode(frames,fmt):
    """Return bytes only if every decoded image matches its input at write time.

    Intended for ordinary, locally generated NumPy frames; no disk output.
    This checks exact ordered pixels, shape and dtype, not timing or metadata.
    """
    import numpy as np
    import imageio.v3 as iio
    if fmt not in ("TIFF","APNG"):raise ValueError("TIFF or APNG required")
    out=BytesIO();expected=[];total=0
    with iio.imopen(out,"w",plugin="pillow",extension=".tiff" if fmt=="TIFF" else ".png") as writer:
        for frame in frames:
            rec=frame_record(frame,fmt);total+=frame.nbytes
            if len(expected)>=MAX_FRAMES or total>MAX_PIXELS_BYTES:raise ValueError("aggregate frame budget")
            if expected and (rec["shape"],rec["dtype"])!=(expected[0]["shape"],expected[0]["dtype"]):
                raise ValueError("uniform frame shape and dtype required")
            # The writer may retain data until close. Detach from the producer
            # before it advances and mutates the same array/view.
            owned=np.array(frame,copy=True,order="C")
            expected.append(rec);writer.write(owned)
        if not expected:raise ValueError("at least one frame required")
    raw=out.getvalue()
    if decode(raw,fmt)!=expected:
        raise ValueError("decoded frame sequence differs from write-time snapshot")
    return raw
