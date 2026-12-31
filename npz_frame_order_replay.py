"""Actual imageio NPZ writer/reader over distinct, silent synthetic images."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from npz_frame_order_receipt import digest,review
def run():
    import imageio
    import imageio.v2 as io
    import numpy as np
    rows=[]
    with TemporaryDirectory() as d:
        p=Path(d)/"frames.npz"
        for n in (1,9,10,11,12,20,100):
            for channels in (None,3,4):
                frames=[np.full((8,9) if channels is None else (8,9,channels),i,np.uint8) for i in range(n)]
                plan={"frames":[digest(a) for a in frames]}
                io.mimwrite(p,frames,format="NPZ");raw=p.read_bytes()
                result=review(raw,plan)
                assert result["source_match"] and result["read_count"]==n
                expected_order=sorted(range(n),key=lambda i:f"arr_{i}")
                assert result["reader_wrong_positions"]==[i for i,v in enumerate(expected_order) if i!=v]
                assert p.read_bytes()==raw
                rows.append({"frames":n,"channels":channels,**result})
    return {"imageio":imageio.__version__,"numpy":np.__version__,"rows":rows}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
