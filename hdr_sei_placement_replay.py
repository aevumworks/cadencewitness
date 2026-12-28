"""Native silent HDR metadata placement experiment; no source footage."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from hdr_sei_placement import review
from hevc_sample_entry_receipt import review as hevc_review
from hdr_side_data_receipt import probe as hdr_probe, compare

BASE="lossless=1:pools=none:frame-threads=1:log-level=error:repeat-headers=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc"
MASTER=":master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,50)"
CLL=":max-cll=1000,400"


def run(*args):
    return subprocess.run(["ffmpeg","-v","error","-y",*map(str,args)],capture_output=True,timeout=30,check=True).stdout


def replay():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        def encode(name,metadata):
            p=root/(name+".mp4")
            run("-f","lavfi","-i","testsrc2=size=64x64:rate=4:duration=1","-vf","format=yuv420p10le",
                "-c:v","libx265","-threads","1","-x265-params",BASE+metadata,"-tag:v","hvc1","-an",p)
            return p
        def filter(name,source,types):
            p=root/(name+".mp4")
            run("-i",source,"-map","0:v:0","-c","copy","-bsf:v","filter_units=remove_types="+types,"-tag:v","hvc1",p)
            return p
        orig=encode("source",MASTER+CLL)
        duplicate=filter("duplicate",orig,"32|33|34")
        config=filter("config",duplicate,"39|40")
        absent=filter("absent",filter("no-metadata",encode("none",""),"32|33|34"),"39|40")
        missing=filter("master-only",filter("master-source",encode("master",MASTER),"32|33|34"),"39|40")
        def pixels(p):return run("-i",p,"-map","0:v:0","-pix_fmt","yuv420p10le","-f","rawvideo","-")
        data=[("duplicate",duplicate),("config_only",config),("no_selected",absent),("master_option_only",missing)]
        pins={p:hashlib.sha256(p.read_bytes()).hexdigest() for _,p in data}
        cases=[]
        for name,p in data:
            r=review(p)
            cases.append({"name":name,**{k:v for k,v in r.items() if k!="configuration_sha256"},
                          "hvc1_parameter_policy":hevc_review(p)["matches"]})
        a,b=review(duplicate),review(config)
        cfg_equal=a["configuration_sha256"]==b["configuration_sha256"]
        master_only_known=sum(v["content_light"] is not None for v in hdr_probe(missing)[0][1])
        side=compare(hdr_probe(duplicate)[0],hdr_probe(config)[0],["mastering","content_light"])
        pa,pb=pixels(duplicate),pixels(config)
        result={"ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],
                "configuration_equal":cfg_equal,"pixels_equal":pa==pb,"decoded_bytes":len(pa),
                "timeline_and_reported_hdr_equal":bool(side["matches"]),
                "master_option_only_known_light_frames":master_only_known,
                "source_unchanged":all(hashlib.sha256(p.read_bytes()).hexdigest()==pin for p,pin in pins.items()),"cases":cases}
        assert cfg_equal and result["pixels_equal"] and result["timeline_and_reported_hdr_equal"] and result["source_unchanged"]
        assert [c["matches"] for c in cases[:3]]==[False,True,False], cases
        assert all(c["hvc1_parameter_policy"] for c in cases)
        return result


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
