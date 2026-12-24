"""Show a wrong frame sequence despite identical timing and frame membership."""
from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from timeline_receipt import compare, read_video


def replay():
    with TemporaryDirectory(prefix='frame-order-') as directory:
        root=Path(directory);files=[]
        for i in range(1,13):
            path=root/f'frame_{i}.rgb'
            path.write_bytes(bytes((i*19%256,i*43%256,i*71%256))*64*64)
            files.append(path)
        for name,sequence in [('numeric',files),('lexical',sorted(files))]:
            subprocess.run(['ffmpeg','-v','error','-f','rawvideo','-pixel_format','rgb24',
             '-video_size','64x64','-framerate','30','-i','pipe:0','-an','-c:v','ffv1',
             '-pix_fmt','bgr0',str(root/f'{name}.mkv')],
             input=b''.join(p.read_bytes() for p in sequence),check=True,capture_output=True)
        a=read_video(root/'numeric.mkv');b=read_video(root/'lexical.mkv')
        result={'timeline_receipt':compare(a,b),
                'same_frame_hash_multiset':Counter(a[1])==Counter(b[1]),
                'distinct_reference_frames':len(set(a[1])),
                'different_frame_positions':sum(x!=y for x,y in zip(a[1],b[1])),
                'control_matches':compare(a,a)['matched']}
        if not(result['timeline_receipt']['same_exact_pts'] and not result['timeline_receipt']['matched']
               and result['same_frame_hash_multiset'] and result['distinct_reference_frames']==12
               and result['different_frame_positions']==11 and result['control_matches']):
            raise RuntimeError(f'unexpected fixture result: {result}')
        return result


if __name__=='__main__':
    print(json.dumps(replay(),indent=2))
