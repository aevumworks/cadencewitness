"""Synthetic flat-color rotation: check convex blend range, no external images."""
import itertools,json,collections
from flat_alpha_receipt import review,pin
import numpy as np,cv2
from moviepy import ColorClip,CompositeVideoClip,ImageClip,vfx
cases=[]
for angle,resample,pair in itertools.product((0,13,30,45,90,135),("nearest","bilinear","bicubic"),
 (((240,240,240),(250,250,250)),((80,120,220),(200,210,230)),((250,240,230),(10,20,30)),((0,255,20),(255,0,40)))):
 fg,bg=pair
 color=ColorClip((60,60),color=fg,duration=1).with_mask()
 backdrop=ColorClip((200,200),color=bg,duration=1)
 rot=color.with_effects([vfx.Rotate(angle,resample=resample)])
 mask=rot.mask.get_frame(0)
 clipped=np.clip(mask,0,1)
 # Same native interpolation geometry. For a uniform foreground the
 # straight RGB at all covered pixels is by definition the original color.
 bounded=rot.with_mask(ImageClip(clipped,is_mask=True,duration=1))
 uniform=ColorClip(rot.size,color=fg,duration=1).with_mask(ImageClip(clipped,is_mask=True,duration=1))
 lo=np.minimum(fg,bg);hi=np.maximum(fg,bg)
 h,w=mask.shape
 sy=(200-h)//2;sx=(200-w)//2
 ref=np.broadcast_to(np.array(bg,dtype=float),(200,200,3)).copy()
 ref[sy:sy+h,sx:sx+w]=clipped[...,None]*np.array(fg)+(1-clipped[...,None])*np.array(bg)
 for route,clip in (("native",rot),("clip-mask",bounded),("constant-foreground",uniform)):
  frame=CompositeVideoClip([backdrop,clip.with_position("center")]).get_frame(0)
  rawmask=np.asarray(clipped,dtype="<f4").tobytes()
  plan=json.dumps({"frame":[200,200],"mask":[w,h],"offset":[sx,sy],"foreground":list(fg),"background":list(bg),"mask_sha256":pin(rawmask),"tolerance":1}).encode()
  receipt=review(plan,pin(plan),rawmask,np.asarray(frame,dtype=np.uint8).tobytes())
  outside=np.any((frame<lo-1)|(frame>hi+1),axis=2)
  error=np.abs(frame.astype(float)-ref)
  assert receipt["different_pixels"]==int(np.any(error>1.000001,axis=2).sum()) and receipt["out_of_convex_bounds_pixels"]==int(outside.sum()),receipt
  cases.append({"angle":angle,"resample":resample,"foreground":fg,"background":bg,"route":route,"mask_range":[float(np.min(mask if route=="native" else clipped)),float(np.max(mask if route=="native" else clipped))],"out_of_convex_bounds":int(outside.sum()),"diff_from_reference":int(np.any(error>1.000001,axis=2).sum())})
counts={}
for route in ("native","clip-mask","constant-foreground"):
 for method in ("nearest","bilinear","bicubic"):
  subset=[r for r in cases if r["route"]==route and r["resample"]==method]
  counts[route+"-"+method]={"cases":len(subset),"invalid_mask":sum(r["mask_range"][0]<0 or r["mask_range"][1]>1 for r in subset),"out_of_bounds":sum(r["out_of_convex_bounds"]>0 for r in subset),"different_from_reference":sum(r["diff_from_reference"]>0 for r in subset)}
assert all(counts["constant-foreground-"+method]["different_from_reference"]==0 for method in ("nearest","bilinear","bicubic"))
assert counts["native-bicubic"]["invalid_mask"]==16
assert counts["clip-mask-bicubic"]["different_from_reference"]==16
assert counts["native-bilinear"]["out_of_bounds"]==8
print(json.dumps({"opencv":cv2.__version__,"numpy":np.__version__,"counts":counts,"rows":cases},sort_keys=True))
