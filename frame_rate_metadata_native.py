"""Actual generated video tracks and synthetic container text declarations."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from frame_rate_metadata_receipt import review

def replay():
    result=[]
    with tempfile.TemporaryDirectory() as d:
      for actual, valid,wrong, count in [('50','50000 1000','500001000',150),('30000/1001','30000 1001','300001001',240),('24','24','24000',72)]:
       for marker,expected in [(valid,'match'),(wrong,'mismatch'),('50 0','invalid_declaration'),('bad','invalid_declaration')]:
        f=Path(d)/'video.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'color=c=red:s=32x32:r={actual}','-frames:v',str(count),'-c:v','libx264','-threads','1','-movflags','use_metadata_tags','-metadata',f'FixtureVideoRate={marker}',str(f)],check=True)
        before=hashlib.sha256(f.read_bytes()).hexdigest()
        data=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-show_format','-of','json',str(f)]))
        tag=data['format']['tags']['FixtureVideoRate']
        assert tag==marker
        out=review(tag,data,0)
        assert out['status']==expected and out['decoded_frames']==count,(actual,marker,data,out)
        assert hashlib.sha256(f.read_bytes()).hexdigest()==before
        result.append({'synthetic_tag':tag,'source_rate':actual,'expected_status':expected,**out})
    return result

if __name__=='__main__':print(json.dumps(replay(),indent=2))
