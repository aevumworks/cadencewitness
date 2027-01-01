"""Observed OTIO roundtrip vs explicitly chosen target-frame rounding policies."""
import hashlib,json,math,subprocess,sys,tempfile
from fractions import Fraction
from pathlib import Path
import opentimelineio as otio
from conform_cut_receipt import plan_rows,nearest,review

def cells(track,style,count):
    segments=[]
    for i in range(count):
        if style=="quarter":r=[24,1];n=1
        elif style=="ntsc":r=[24000,1001];n=3
        elif style=="mixed":r=[24,1] if i%2==0 else [25,1];n=3 if i%3==0 else 1
        elif style=="zero":r=[60,1];n=1
        item={"id":f"s{i}","frames":n,"rate":r};segments.append(item)
        t=otio.opentime.TimeRange(otio.opentime.RationalTime(0,float(Fraction(*r))),otio.opentime.RationalTime(n,float(Fraction(*r))))
        child=otio.schema.Gap(name=item["id"],source_range=t) if i%7==6 else otio.schema.Clip(name=item["id"],source_range=t)
        track.append(child)
    return segments
def dump(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def main():
    rows=[]
    with tempfile.TemporaryDirectory(prefix="otio-conform-") as td:
        root=Path(td)
        for style,count,target in [("quarter",8,[30,1]),("ntsc",64,[30000,1001]),("mixed",512,[30,1]),("zero",4,[24,1])]:
            track=otio.schema.Track(name="track");segments=cells(track,style,count)
            timeline=otio.schema.Timeline(name="fixture");timeline.tracks.append(track)
            raw=otio.adapters.write_to_string(timeline,adapter_name="otio_json")
            native=otio.adapters.read_from_string(raw,adapter_name="otio_json")
            plan={"target_rate":target,"segments":segments};expected,exact=plan_rows(plan)
            elapsed=Fraction(0);naive=[];current=0;max_error=0.0
            for seg,child in zip(segments,native.tracks[0]):
                assert child.name==seg["id"]
                source=Fraction(seg["frames"],1)*Fraction(*target)/Fraction(*seg["rate"])
                rr=child.range_in_parent()
                start=rr.start_time.rescaled_to(float(Fraction(*target))).value
                duration=rr.duration.rescaled_to(float(Fraction(*target))).value
                max_error=max(max_error,abs(start-float(elapsed)),abs(duration-float(source)))
                assert math.isclose(start,float(elapsed),abs_tol=1e-8,rel_tol=0)
                # Downstream conform policy, not an OTIO bug: quantize each source duration separately.
                n=nearest(source);naive.append({"id":seg["id"],"start":current,"end":current+n});current+=n;elapsed+=source
            assert elapsed==exact
            policies=[("prefix_boundaries",expected),("independent_clip_round",naive)]
            if all(x["end"]>x["start"] for x in expected):
                shifted=[dict(x) for x in expected]
                for i in range(len(shifted)-1):
                    if shifted[i+1]["end"]-shifted[i+1]["start"]>=2:
                        shifted[i]["end"]+=1;shifted[i+1]["start"]+=1;break
                else:raise AssertionError("fixture must permit shifted inner cut")
                policies.append(("same_total_shifted_cut",shifted))
            for policy,candidate in policies:
                a=dump(plan);b=dump(candidate);pin=hashlib.sha256(a).hexdigest()
                report=review(a,b,pin)
                approved=root/"approved.json";actual=root/"actual.json";approved.write_bytes(a);actual.write_bytes(b)
                p=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("conform_cut_receipt.py")),str(approved),str(actual),"--require-approved-sha256",pin],capture_output=True,timeout=15)
                assert p.returncode==int(not report["matches"]) and json.loads(p.stdout)==report
                if policy=="same_total_shifted_cut":assert not report["matches"] and report["actual_end"]==report["expected_end"] and len(report["changed_boundaries"])==2
                rows.append({"case":style,"policy":policy,"native_roundtrip_segments":count,"native_fractional_boundary_within_1e_8":max_error<=1e-8,
                             "changed_boundary_count":len(report["changed_boundaries"]),"zero_frame_segments":len(report["zero_frame_segments"]),
                             "exact_total_target_frames":report["exact_total_target_frames"],"expected_end":report["expected_end"],"actual_end":report["actual_end"],"matches":report["matches"]})
    print(json.dumps({"otio":otio.__version__,"cases":rows},sort_keys=True,indent=2))
if __name__=="__main__":main()
