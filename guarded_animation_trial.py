"""Actual local opaque animation export guard controls; generates synthetic still-color frames."""
import contextlib,io,os
from unittest.mock import patch
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from animation_delay_receipt import quantize_gif
from animation_delivery_receipt import capture

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def trial():
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);frames=[Image.new("RGBA",(8,8),c) for c in ("red","lime","blue","yellow")]
        delays=[17,33,41,59];source=d/"approved.png"
        frames[0].save(source,format="PNG",save_all=True,append_images=frames[1:],duration=delays,loop=0)
        for frame in frames:frame.close()
        sp=digest(source)
        cases=[
            ("exact","PNG",4,delays,"exact",0),
            ("exact_loop2","PNG",4,delays,"exact",0),
            ("webp_exact","WEBP",4,delays,"exact",0),
            ("gif_balanced","GIF",4,quantize_gif(delays),"cumulative-gif",0),
            ("short_option","PNG",4,[17],"exact",1),
            ("surplus_option","PNG",4,delays+[300],"exact",1),
            ("source_roster","PNG",3,[17,33,41],"exact",1),
            ("wrong_delay","PNG",4,[20]*4,"exact",1),
            ("gif_exact","GIF",4,delays,"exact",1),
            ("existing_destination","PNG",4,delays,"exact",2),
            ("wrong_source_pin","PNG",4,delays,"exact",2),
            ("wrong_plan_pin","PNG",4,delays,"exact",2),
        ]
        rows=[]
        for name,fmt,n,duration,mode,code in cases:
            plan=d/(name+".json");plan.write_text(json.dumps({"format":fmt,"source_frames":n,"loop":2 if name=="exact_loop2" else 0,"options":{"duration":duration}}),encoding="utf8")
            pp=digest(plan);output=d/(name+{"GIF":".gif","PNG":".png","WEBP":".webp"}[fmt])
            if name=="existing_destination":output.write_bytes(b"preserve existing")
            cmd=[sys.executable,str(Path(__file__).with_name("guarded_animation_export.py")),str(source),str(plan),str(output),
                "--require-source-sha256","0"*64 if name=="wrong_source_pin" else sp,
                "--require-plan-sha256","0"*64 if name=="wrong_plan_pin" else pp,"--mode",mode]
            r=subprocess.run(cmd,capture_output=True,timeout=15)
            report=json.loads(r.stdout)
            assert r.returncode==code,(name,report,r.stderr)
            assert report["published"]==(code==0)
            assert digest(plan)==pp and digest(source)==sp
            assert output.exists()==(code==0 or name=="existing_destination")
            if name=="existing_destination":assert output.read_bytes()==b"preserve existing"
            if code==0:
                assert capture(output)["sha256"]==report["receipt"]["observed_sha256"]
                assert report["output_loop_declaration"]==(2 if name=="exact_loop2" else 0)
            assert not list(d.glob(".animation-guard-*"))
            rows.append({"case":name,"exit":code,"status":report["status"],"published":report["published"]})
        from guarded_animation_export import main
        race=d/"race.png";p=d/"race-plan.json"
        p.write_text(json.dumps({"format":"PNG","source_frames":4,"loop":0,"options":{"duration":delays}}));pp=digest(p)
        real_link=os.link
        def competing_link(stage,target):
            Path(target).write_bytes(b"other writer")
            return real_link(stage,target)
        out=io.StringIO()
        with patch("guarded_animation_export.os.link",side_effect=competing_link),contextlib.redirect_stdout(out):
            rc=main([str(source),str(p),str(race),"--require-source-sha256",sp,"--require-plan-sha256",pp,"--mode","exact"])
        report=json.loads(out.getvalue())
        assert rc==2 and not report["published"] and race.read_bytes()==b"other writer"
        assert not list(d.glob(".animation-guard-*")) and digest(source)==sp and digest(p)==pp
        rows.append({"case":"destination_created_during_commit","exit":rc,"status":report["status"],"published":report["published"]})
        return {"cases":rows,"source_and_plans_unchanged":True,"temporary_stages_cleaned":True}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
