"""Replay lossless audiovisual placement with independent picture and pulse markers."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import wave
import struct
from fractions import Fraction

W, H, RATE, FPS = 64, 96, 48000, 25
MARKERS = (10, 30, 50)


def run(*args):
    return subprocess.check_output(args, stderr=subprocess.PIPE)


def probe(path, stream):
    result = json.loads(run("ffprobe", "-v", "error", "-select_streams", stream,
                            "-show_streams", "-show_frames", "-show_entries",
                            "stream=time_base:frame=best_effort_timestamp,nb_samples",
                            "-of", "json", str(path)))
    return Fraction(result["streams"][0]["time_base"]), result["frames"]


def detect(path):
    video = run("ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
                "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1")
    audio = run("ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1")
    vt, vframes = probe(path, "v:0")
    at, aframes = probe(path, "a:0")
    video_times = [int(f["best_effort_timestamp"]) * vt for f in vframes]
    assert len(video) == W * H * len(video_times)
    assert all(b > a for a, b in zip(video_times, video_times[1:]))
    flashes = [t for i,t in enumerate(video_times)
               if video[i*W*H:(i+1)*W*H] == bytes([255]) * (W*H)]
    samples = list(struct.iter_unpack("<hh", audio))
    pulses, offset, last = [], 0, False
    for frame in aframes:
        start = int(frame["best_effort_timestamp"]) * at
        n = int(frame["nb_samples"])
        for i, sample in enumerate(samples[offset:offset+n]):
            active = sample != (0,0)
            if active and not last:
                pulses.append(start + Fraction(i,RATE))
            last = active
        offset += n
    assert offset == len(samples)
    assert len(flashes) == len(pulses) == len(MARKERS)
    return {"video_sha256": hashlib.sha256(video).hexdigest(),
            "audio_sha256": hashlib.sha256(audio).hexdigest(),
            "video_frames": len(video_times), "audio_samples": len(samples),
            "picture_ms": [str(t*1000) for t in flashes],
            "pulse_ms": [str(t*1000) for t in pulses],
            "lag_ms": [str((b-a)*1000) for a,b in zip(flashes,pulses)]}


def replay():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        raw, visual, sound = root/"video.gray",root/"visual.mkv",root/"pulses.wav"
        raw.write_bytes(b"".join(bytes([255 if i in MARKERS else 0])*(W*H)
                                 for i in range(3*FPS)))
        run("ffmpeg","-v","error","-f","rawvideo","-pix_fmt","gray","-s",f"{W}x{H}",
            "-r",str(FPS),"-i",str(raw),"-c:v","ffv1",str(visual))
        # Vary frame timestamps without changing the decoded pixel sequence.
        warped = root/"warped.mkv"
        expr = (r"settb=1/1000,setpts=PTS+if(between(PTS\,400\,1200)\,"
                r"(PTS-400)/4\,if(between(PTS\,1200\,2000)\,(2000-PTS)/4\,0))")
        run("ffmpeg","-v","error","-i",str(visual),"-vf",expr,
            "-fps_mode","passthrough","-enc_time_base","1:1000","-c:v","ffv1",str(warped))
        starts = {m*RATE//FPS for m in MARKERS}
        with wave.open(str(sound),"wb") as out:
            out.setparams((2,2,RATE,0,"NONE","not compressed"))
            out.writeframes(b"".join(struct.pack("<hh",*( (1000,1000) if i in starts else (0,0)))
                                    for i in range(3*RATE)))
        rows = {}
        for name,vshift,ashift in (("approved","0","0"),("audio_late","0","0.2"),
                                   ("common_shift","0.2","0.2"),("mid_picture_late","0","0")):
            dest=root/(name+".mkv")
            source = warped if name == "mid_picture_late" else visual
            run("ffmpeg","-v","error","-copyts","-itsoffset",vshift,"-i",str(source),
                "-itsoffset",ashift,"-i",str(sound),"-map","0:v:0","-map","1:a:0",
                "-c:v","copy","-af","asetnsamples=n=480:p=0","-c:a","pcm_s16le",
                "-avoid_negative_ts","disabled",str(dest))
            rows[name]=detect(dest)
        return rows


if __name__ == "__main__":
    rows = replay()
    print(json.dumps(rows, indent=2, sort_keys=True))
    reference = rows["approved"]
    for row in rows.values():
        for key in ("audio_samples", "audio_sha256", "video_frames", "video_sha256"):
            assert row[key] == reference[key]
    assert reference["picture_ms"] == reference["pulse_ms"] == ["400", "1200", "2000"]
    assert rows["audio_late"]["picture_ms"] == reference["picture_ms"]
    assert rows["audio_late"]["lag_ms"] == ["200"] * 3
    assert rows["common_shift"]["picture_ms"] == rows["common_shift"]["pulse_ms"] == ["600", "1400", "2200"]
    assert rows["mid_picture_late"]["picture_ms"] == ["400", "1400", "2000"]
    assert rows["mid_picture_late"]["pulse_ms"] == reference["pulse_ms"]
    assert rows["mid_picture_late"]["lag_ms"] == ["0", "-200", "0"]
