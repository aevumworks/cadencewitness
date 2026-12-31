"""Bounded in-memory animation encoding with explicit timing and option roster."""
from fractions import Fraction
from io import BytesIO

FORMATS={"GIF","PNG","WEBP","AVIF"}


def validate(frame_count, format, duration, *, default_image=False, disposal=None, blend=None):
    """Validate all option cardinalities before opening an output buffer.

    A PNG default image is a poster, not one of its timed animation frames.
    Only explicit integer millisecond durations are accepted.
    """
    if (type(frame_count) is not int or not 2<=frame_count<=128 or type(format) is not str or format not in FORMATS
            or type(default_image) is not bool or (default_image and format!="PNG")):
        raise ValueError("unsupported frame roster or format")
    count=frame_count-int(default_image)
    if count<2:
        raise ValueError("at least two timed frames required")
    def values(name,items,allowed):
        if type(items) is not list or len(items)!=count or any(type(v) is not int or not allowed(v) for v in items):
            raise ValueError(f"{name} requires exactly {count} permitted integer values")
        return list(items)
    timing=values("duration",duration,lambda v: 1<=v<=60000 and (format!="GIF" or v%10==0))
    options={"duration":timing}
    if disposal is not None:
        if format not in ("GIF","PNG"):
            raise ValueError("disposal is not supported by this format")
        options["disposal"]=values("disposal",disposal,lambda v:0<=v<=(3 if format=="GIF" else 2))
    if blend is not None:
        if format!="PNG":
            raise ValueError("blend is only supported in PNG")
        options["blend"]=values("blend",blend,lambda v:0<=v<=1)
    if default_image:
        options["default_image"]=True
    return options


def encode_checked(frames,format,duration,*,default_image=False,disposal=None,blend=None):
    """Encode synthetic/user-provided single-frame RGBA images in memory.

    Return bytes only if the decoded frame count and durations match exactly.
    No file is written, and no promise is made about pixel or disposal equality.
    """
    if type(frames) is not list:
        raise ValueError("explicit frame list required")
    opts=validate(len(frames),format,duration,default_image=default_image,disposal=disposal,blend=blend)
    from PIL import Image
    if any(not isinstance(f,Image.Image) or getattr(f,"n_frames",1)!=1 or f.mode!="RGBA" for f in frames):
        raise ValueError("single-frame RGBA images required")
    size=frames[0].size
    if any(f.size!=size for f in frames) or size[0]*size[1]*len(frames)>16_000_000:
        raise ValueError("shared bounded canvas required")
    out=BytesIO()
    frames[0].save(out,format,save_all=True,append_images=frames[1:],loop=0,**opts)
    raw=out.getvalue()
    with Image.open(BytesIO(raw)) as decoded:
        if decoded.n_frames!=len(frames) or bool(decoded.info.get("default_image",False))!=default_image:
            raise ValueError("encoded frame roster differs")
        for index,expected in enumerate(duration,start=int(default_image)):
            decoded.seek(index);decoded.load()
            value=decoded.info.get("duration")
            if value is None or Fraction(str(value))!=expected:
                raise ValueError("encoded frame duration differs")
    return raw
