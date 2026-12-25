"""Replay a stereo routing mix-up invisible to symmetric mono checks."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import wave


def run(*args):
    return subprocess.check_output(args, stderr=subprocess.PIPE)


def pcm(path, filter_expr=None, channels=2):
    args = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0"]
    if filter_expr:
        args += ["-af", filter_expr]
    args += ["-ac", str(channels), "-f", "s16le", "-c:a", "pcm_s16le", "pipe:1"]
    return run(*args)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fixture(path):
    # Distinct, short numerical test pulses; no speech, music, or recording.
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        out.writeframes(b"".join(struct.pack("<hh",
            1200 if 4800 <= i < 4900 else 0,
            1200 if 24000 <= i < 24100 else 0) for i in range(48000)))


def replay():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        source = root / "test.wav"
        fixture(source)
        filters = {"reference": None, "swap": "pan=stereo|c0=c1|c1=c0",
                   "duplicate_left": "pan=stereo|c0=c0|c1=c0"}
        rows = {}
        for name, expression in filters.items():
            path = root / f"{name}.flac"
            args = ["ffmpeg", "-v", "error", "-i", str(source)]
            if expression:
                args += ["-af", expression]
            run(*args, "-c:a", "flac", str(path))
            probe = json.loads(run("ffprobe", "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,sample_rate,channels,channel_layout,duration_ts,time_base",
                "-of", "json", str(path)))["streams"][0]
            stereo = pcm(path)
            channels = list(zip(*struct.iter_unpack("<hh", stereo)))
            mono = pcm(path, "pan=mono|c0=0.5*c0+0.5*c1", channels=1)
            channel_hashes = [digest(struct.pack(f"<{len(c)}h", *c)) for c in channels]
            rows[name] = {"stream": probe, "samples_per_channel": len(channels[0]),
                "mono_sha256": digest(mono), "stereo_sha256": digest(stereo),
                "ordered_channel_sha256": channel_hashes,
                "first_nonzero_sample": [next(i for i, v in enumerate(c) if v) for c in channels]}
        return rows


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
