"""Native grayscale stack delivery compared to actual TIFF page rosters."""
import hashlib,io,itertools,json
import imageio
import imageio.v3 as iio
import numpy as np
import tifffile
from PIL import Image,__version__ as pillow_version
from tiff_page_receipt import frame_hash,review


def encode(stack,photo,route):
    if route=='imageio':return iio.imwrite('<bytes>',stack,extension='.tiff',plugin='tifffile',photometric=photo)
    b=io.BytesIO();tifffile.imwrite(b,stack,photometric=photo);return b.getvalue()


def run():
    rows=[]
    for n,dtype,photo,strided,route in itertools.product((1,2,3,4,5,8),('uint8','uint16'),('minisblack','miniswhite'),(False,True),('imageio','tifffile')):
        # Every selected frame has distinct source pixels and two spatial axes.
        a=np.arange(n*11*26,dtype=np.uint32).reshape(n,11,26).astype(dtype)[:,:,::2]
        if not strided:a=np.ascontiguousarray(a)
        plan=dict(height=11,width=13,dtype=dtype,photometric=photo,frames=[frame_hash(f,dtype) for f in a])
        raw=encode(a,photo,route)
        with tifffile.TiffFile(io.BytesIO(raw)) as t:
            count=len(t.pages);samples=[int(p.samplesperpixel) for p in t.pages];logical_match=np.array_equal(t.asarray(),a)
        try:
            with Image.open(io.BytesIO(raw)) as im:pillow_count=im.n_frames
        except OSError:pillow_count=None
        r=review(raw,plan)
        # Independent native page roster and array-level observations on ordinary generated files.
        expected=count==n and samples==[1]*n and logical_match
        if r['accepted']!=expected:raise ValueError('native receipt disagreement')
        rows.append(dict(n=n,dtype=dtype,photometric=photo,strided=strided,producer=route,pages=count,samples=samples,logical_match=bool(logical_match),pillow_pages=pillow_count,receipt=r['accepted']))
    return dict(imageio=imageio.__version__,numpy=np.__version__,tifffile=tifffile.__version__,pillow=pillow_version,rows=rows)

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
