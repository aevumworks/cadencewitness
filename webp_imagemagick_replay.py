"""Native ImageMagick coalescing comparison on the authored WebP blend fixture."""
import json
from pathlib import Path
import subprocess
import tempfile

from webp_blend_replay import fixtures,observe

MODES={"plain":["-coalesce"],
       "alpha_before":["-alpha","on","-coalesce"],
       "alpha_after":["-coalesce","-alpha","on"],
       "background_none":["-background","none","-coalesce"]}


def replay():
    version=subprocess.check_output(["magick","-version"],text=True).splitlines()[0]
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        source=Path(tmp)/"fixture.webp"
        for kind,variants in fixtures().items():
            for blend,data in variants.items():
                source.write_bytes(data)
                frames=observe(data)["playback"]
                expected=bytes(channel for frame in frames for pixel in frame["rgba"] for channel in pixel)
                for mode,flags in MODES.items():
                    actual=subprocess.run(["magick",str(source),*flags,"-depth","8","RGBA:-"],
                                          capture_output=True,timeout=15,check=True).stdout
                    if len(actual)!=len(expected):raise ValueError("unexpected native coalesced frame roster")
                    differing=[i for i in range(len(expected)//4)
                               if actual[i*4:i*4+4]!=expected[i*4:i*4+4]]
                    lost=[i for i in differing if expected[i*4+3]==0 and actual[i*4+3]!=0]
                    rows.append({"kind":kind,"blend":blend,"mode":mode,"rgba_matches":not differing,
                                 "different_pixel_indices":differing,"lost_transparency_pixel_indices":lost})
    return {"imagemagick":version,"rows":rows}


if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
