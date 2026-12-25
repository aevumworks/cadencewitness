import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from frame_sequence_receipt import inspect
from timeline_receipt import read_video, compare


class FrameSequenceTest(unittest.TestCase):
    def test_inventory_boundaries(self):
        with TemporaryDirectory() as t:
            p=Path(t)
            for i in (99,100,101):
                (p/f'frame_{i:02}.png').write_bytes(b'not a decoded image')
            (p/'notes.txt').write_text('ignored')
            self.assertTrue(inspect(p,'frame_%02d.png',99,3)['matched'])
            (p/'frame_100.png').write_bytes(b'')
            (p/'frame_0101.png').write_bytes(b'x')
            (p/'frame_102.png').mkdir()
            report=inspect(p,'frame_%02d.png',99,4)
            self.assertEqual(report['nonregular_or_empty_indices'],[100,102])
            self.assertEqual(report['unexpected_names'],['frame_0101.png'])
            self.assertFalse(report['matched'])
            self.assertEqual(inspect(p,'frame_%02d.png',98,5)['missing_indices'],[98])
            for pattern,start,count in [('../%d.png',1,1),('frame_%99d.png',1,1),('x.png',0,1),('x%d.png',-1,1),('x%d.png',0,100001)]:
                with self.assertRaises(ValueError):
                    inspect(p,pattern,start,count)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'requires FFmpeg tools')
    def test_actual_numbered_image_input(self):
        with TemporaryDirectory() as t:
            root=Path(t)
            results={}
            for name,ids in [('complete',range(1,7)),('gap',[1,2,4,5,6]),('leading',[2,3,4,5,6])]:
                d=root/name;d.mkdir()
                for i in ids:
                    (d/f'frame_{i:03}.ppm').write_bytes(b'P6\n16 16\n255\n'+bytes([i*30,50,100])*256)
                check=inspect(d,'frame_%03d.ppm',1,6)
                out=root/(name+'.mkv')
                command=['ffmpeg','-v','error','-framerate','25','-start_number','1','-i',str(d/'frame_%03d.ppm'),'-an','-c:v','ffv1','-pix_fmt','bgr0',str(out)]
                proc=subprocess.run(command,capture_output=True)
                self.assertEqual(proc.returncode,0,proc.stderr)
                results[name]=(check,read_video(out))
            good, ref=results['complete']
            self.assertTrue(good['matched'])
            self.assertEqual(len(ref[0]),6)
            self.assertEqual(len(set(ref[1])),6)
            for name,missing,positions in [('gap',[3],slice(0,2)),('leading',[1],slice(1,6))]:
                check, video=results[name]
                self.assertEqual(check['missing_indices'],missing)
                self.assertFalse(check['matched'])
                self.assertEqual(video[1],ref[1][positions])
                self.assertEqual([str(x) for x in video[0]],[str(i*40) for i in range(len(video[1]))])
                self.assertFalse(compare(ref,video)['matched'])
            self.assertTrue(compare(ref,ref)['matched'])
            strict=subprocess.run(['ffmpeg','-v','error','-framerate','25','-start_number','1','-start_number_range','1',
              '-i',str(root/'leading'/'frame_%03d.ppm'),'-an','-c:v','ffv1',str(root/'strict.mkv')],capture_output=True)
            self.assertNotEqual(strict.returncode,0)
            self.assertFalse((root/'strict.mkv').exists())
