"""Compare exact ordered decoded channels of two trusted 16-bit stereo FLAC files."""
import argparse
from fractions import Fraction
import hashlib
import json
import io
import wave
from pathlib import Path
import subprocess


def run(args):
    return subprocess.run(args, check=True, capture_output=True, timeout=30).stdout


def observe(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("expected a small local file")
    streams = json.loads(run(["ffprobe", "-v", "error", "-show_streams",
        "-of", "json", str(path)]))["streams"]
    if len(streams) != 1:
        raise ValueError("expected exactly one FLAC stream")
    stream = streams[0]
    if (stream.get("codec_name"), stream.get("sample_fmt"), stream.get("channel_layout"),
        stream.get("channels"), stream.get("bits_per_raw_sample")) != (
            "flac", "s16", "stereo", 2, "16"):
        raise ValueError("unsupported audio layout or sample format")
    rate = int(stream["sample_rate"])
    count = Fraction(stream["time_base"]) * int(stream["duration_ts"]) * rate
    if not 1 <= rate <= 96000 or count.denominator != 1 or not 0 < count <= 60 * rate:
        raise ValueError("unsupported sample rate or duration")
    raw = run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
               "-map", "0:a:0", "-t", "60.001", "-c:a", "pcm_s16le",
               "-f", "s16le", "pipe:1"])
    count = int(count)
    if len(raw) != 4 * count:
        raise ValueError("decoded count differs from declared count")
    # Each sample contributes exactly two bytes per position.
    left = raw[0::4] + raw[1::4]
    right = raw[2::4] + raw[3::4]
    return rate, count, tuple(hashlib.sha256(b).digest() for b in (left, right))


def compare(reference, candidate):
    rate, count, hashes = observe(reference)
    other_rate, other_count, other = observe(candidate)
    changed = [label for label, a, b in zip(("left", "right"), hashes, other) if a != b]
    same_shape = (rate, count) == (other_rate, other_count)
    return {"matched": same_shape and not changed,
            "sample_rate_match": rate == other_rate,
            "sample_count_match": count == other_count,
            "changed_channels": changed,
            "exact_channel_swap": same_shape and len(changed) == 2 and hashes == other[::-1]}


def wav_observe(path,require_sha256=None):
    path=Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size>64*1024*1024:
        raise ValueError("small settled local WAV required")
    with path.open("rb") as f:data=f.read(64*1024*1024+1)
    if len(data)>64*1024*1024 or (require_sha256 is not None and hashlib.sha256(data).hexdigest()!=require_sha256):
        raise ValueError("WAV size or reference pin")
    with wave.open(io.BytesIO(data),"rb") as f:
        rate,count,channels=f.getframerate(),f.getnframes(),f.getnchannels()
        if f.getcomptype()!="NONE" or f.getsampwidth()!=2 or channels not in (1,2) or not 1<=rate<=96000 or not 0<count<=60*rate:
            raise ValueError("bounded PCM16 mono/stereo required")
        raw=f.readframes(count)
    if len(raw)!=count*channels*2:raise ValueError("incomplete sample data")
    return rate,count,channels,raw

def compare_wav(reference,candidate,pin):
    rate,count,ch,raw=wav_observe(reference,pin)
    other_rate,other_count,other_ch,other=wav_observe(candidate)
    rate_match=rate==other_rate;count_match=count==other_count;channel_match=ch==other_ch
    repeated=False
    if rate_match and ch==other_ch==1 and other_count==2*count:
        repeated=(other[0::4]==raw[0::2] and other[1::4]==raw[1::2] and
                  other[2::4]==raw[0::2] and other[3::4]==raw[1::2])
    same_samples=channel_match and count_match and raw==other
    return {"matched":rate_match and same_samples,"format":"pcm16_wav",
            "sample_rate_match":rate_match,"sample_count_match":count_match,
            "channel_count_match":channel_match,"ordered_sample_bytes_match":same_samples,
            "reference_frames":count,"candidate_frames":other_count,
            "exact_mono_sample_repeat":repeated}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("candidate")
    p.add_argument("--wav-pcm16",action="store_true",help="inspect bounded mono/stereo PCM16 WAV without FFmpeg")
    p.add_argument("--require-reference-sha256")
    args = p.parse_args(argv)
    try:
        if args.wav_pcm16:
            if args.require_reference_sha256 is None:raise ValueError("independent reference pin required")
            result=compare_wav(args.reference,args.candidate,args.require_reference_sha256)
        else:
            if args.require_reference_sha256 is not None:raise ValueError("reference pin option requires --wav-pcm16")
            result = compare(args.reference, args.candidate)
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError, subprocess.SubprocessError,wave.Error,EOFError):
        print(json.dumps({"matched": None, "status": "review_unavailable"}))
        return 2
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
