"""One-minute PCM delivery trial, no FFmpeg, packages, or external media."""
import hashlib,json,struct,subprocess,sys,tempfile,wave
from pathlib import Path

def write_wav(path,samples,channels=1,rate=48000):
    with wave.open(str(path),"wb") as f:
        f.setparams((channels,2,rate,0,"NONE","not compressed"))
        f.writeframes(struct.pack("<"+"h"*len(samples),*samples))

def trial():
    script=Path(__file__).resolve().with_name("audio_channel_receipt.py")
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        # Original short numeric diagnostic ramp, never music or speech.
        samples=[(i*127)%4093-2046 for i in range(4800)]
        approved=root/"approved.wav";write_wav(approved,samples)
        pin=hashlib.sha256(approved.read_bytes()).hexdigest()
        cases=[]
        def check(name,file,exit_expected,flag=None,expected=None,reference_pin=pin):
            proc=subprocess.run([sys.executable,"-S","-B",str(script),str(approved),str(file),
                                 "--wav-pcm16","--require-reference-sha256",reference_pin],
                                capture_output=True,text=True,timeout=20)
            if proc.returncode!=exit_expected:
                raise RuntimeError(f"{name}: expected status {exit_expected}, got {proc.returncode}")
            result=json.loads(proc.stdout)
            if flag is not None and result.get(flag)!=expected:
                raise RuntimeError(f"{name}: expected {flag}={expected}")
            cases.append({"case":name,"exit":proc.returncode,"matched":result.get("matched"),
                          "exact_mono_sample_repeat":result.get("exact_mono_sample_repeat")})
        same=root/"correct.wav";write_wav(same,samples)
        check("correct_delivery",same,0)
        repeated=root/"repeated.wav";write_wav(repeated,[i for x in samples for i in (x,x)])
        check("twice_each_mono_sample",repeated,1,"exact_mono_sample_repeat",True)
        same_length=root/"same_length_wrong_content.wav"
        changed=samples[:];changed[400]+=1;write_wav(same_length,changed)
        check("same_duration_changed_sample",same_length,1,"sample_count_match",True)
        slower=root/"different_rate.wav";write_wav(slower,samples,rate=24000)
        check("same_samples_wrong_rate",slower,1,"sample_rate_match",False)
        stereo=root/"unexpected_stereo.wav";write_wav(stereo,[i for x in samples for i in (x,x)],channels=2)
        check("two_channels_not_mono",stereo,1,"channel_count_match",False)
        broken=root/"truncated.wav";broken.write_bytes(same.read_bytes()[:-1])
        check("truncated_pcm",broken,2)
        check("missing_delivery",root/"missing.wav",2)
        check("wrong_reference_approval",same,2,reference_pin="0"*64)
        return {"trial_ok":True,"case_count":len(cases),"cases":cases}

if __name__=="__main__":
    print(json.dumps(trial(),sort_keys=True,indent=2))
