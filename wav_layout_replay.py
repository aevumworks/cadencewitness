"""Actual FFmpeg speaker-mask layout labeling on nonmusical synthetic PCM pulses."""
import hashlib,json,struct,subprocess,tempfile
from pathlib import Path
from wav_layout_receipt import inventory,review


def replay():
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);raw=root/'in.raw'
        for rate in (16000,48000,96000):
            # Six independent isolated diagnostic pulses with distinguishable amplitudes.
            raw.write_bytes(b''.join(struct.pack('<6h',*(1000+100*c if i==10+20*c else 0 for c in range(6))) for i in range(160)))
            expected={ '5.1':0x3f, '5.1(side)':0x60f, 'hexagonal':0x137 }
            approved=None
            for layout,mask in expected.items():
                f=root/(layout+'.wav')
                subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(rate),'-ac','6','-channel_layout',layout,'-i',str(raw),'-c:a','pcm_s16le',str(f)],check=True,timeout=20)
                before=f.read_bytes();probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=channel_layout,channels,sample_rate','-of','json',str(f)],timeout=20))['streams'][0]
                decoded=subprocess.check_output(['ffmpeg','-v','error','-i',str(f),'-map','0:a:0','-c:a','pcm_s16le','-f','s16le','-'],timeout=20)
                own=inventory(f);assert own['speaker_mask']==mask and probe['channel_layout']==layout and decoded==raw.read_bytes() and before==f.read_bytes()
                if approved is None:approved=f;pin=hashlib.sha256(before).hexdigest()
                r=review(approved,f,pin);assert r['matches']==(layout=='5.1') and r['pcm_bytes_match']
                rows.append({'rate':rate,'layout':layout,'mask':mask,'sample_frames':own['frames'],'decoded_bytes_match':True,'receipt':r})
    return {'cases':rows,'layout_matches':sum(r['receipt']['matches'] for r in rows),'all_decoded_bytes_match':True}
if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=2))
