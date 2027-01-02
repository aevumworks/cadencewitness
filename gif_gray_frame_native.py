"""Independent palette-authored GIF frames vs actual native readers."""
import io,json
from gif_gray_frame_receipt import capture,review,sha

def example(w,h,n):
    from PIL import Image
    palette=[255,0,0,0,255,0,0,0,255,255,255,255]+[0]*756
    # Rec.601 rounded values for these four authored pure color samples.
    levels=(76,150,29,255)
    frames=[];expected=[]
    for k in range(n):
        indices=bytes((i+k+(i//w))%4 for i in range(w*h))
        im=Image.frombytes('P',(w,h),indices);im.putpalette(palette);frames.append(im)
        expected.append(dict(shape=[h,w],dtype='uint8',sha256=sha(bytes(levels[i] for i in indices))))
    out=io.BytesIO();frames[0].save(out,'GIF',save_all=True,append_images=frames[1:],duration=[100+20*k for k in range(n)],optimize=False)
    raw=out.getvalue()
    return raw,dict(source_sha256=sha(raw),frames=expected)

def replay():
    import imageio,numpy,PIL
    rows=[]
    for w,h,n in ((4,3,2),(5,7,3),(8,5,4)):
        raw,approved=example(w,h,n);plan=json.dumps(approved,sort_keys=True).encode()
        for method in ('indexed','legacy','v3'):
            observed=capture(raw,sha(raw),method)
            result=review(plan,json.dumps(observed).encode(),sha(plan))
            rows.append(dict(size=[w,h],method=method,n=n,matched=result['matched'],changed=result['changed_ordinals'],shapes=[f['shape'] for f in observed['frames']]))
    return dict(imageio=imageio.__version__,pillow=PIL.__version__,numpy=numpy.__version__,rows=rows)
if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=2))
