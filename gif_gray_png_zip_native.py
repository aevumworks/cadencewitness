"""Replay the source-authored GIFs and independently decode delivered PNGs."""
import io,json
from zipfile import ZipFile
from gif_gray_frame_native import example
from gif_gray_png_zip import encode,review,sha,filename

def run():
    import imageio,PIL
    from PIL import Image
    records=[]
    for w,h,n in ((4,3,2),(5,7,3),(8,5,4)):
        gif,expected=example(w,h,n)
        plan=json.dumps(expected,sort_keys=True).encode()
        result,receipt=encode(gif,plan,sha(plan))
        if not receipt['matched']:raise ValueError('archive receipt failed')
        with ZipFile(io.BytesIO(result)) as z:
            for i,f in enumerate(expected['frames']):
                with Image.open(io.BytesIO(z.read(filename(i))),formats=['PNG']) as im:
                    if im.mode!='L' or list(reversed(im.size))!=f['shape'] or sha(im.tobytes())!=f['sha256']:
                        raise ValueError('independent Pillow PNG decode differs')
        records.append(dict(size=[w,h],frames=n,exact=True))
    return dict(imageio=imageio.__version__,pillow=PIL.__version__,records=records)
if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
