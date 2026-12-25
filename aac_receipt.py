"""Compare AAC packet payloads, exact timestamps, and reported sample trims."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess

from av_anchor_receipt import rational


def digest(value):
    if not isinstance(value, str) or not re.fullmatch(r"SHA256:[0-9a-fA-F]{64}", value):
        raise ValueError("missing or invalid SHA-256")
    return value.lower()


def integer(value):
    if type(value) not in (int, str) or not re.fullmatch(r"-?[0-9]{1,20}", str(value)):
        raise ValueError("expected integer")
    return int(value)


def parse(data):
    streams, packets = data["streams"], data["packets"]
    if len(streams) != 1 or streams[0]["codec_name"] != "aac" or not 1 <= len(packets) <= 100000:
        raise ValueError("expected one selected AAC stream with packets")
    stream = streams[0]
    rate, channels = integer(stream["sample_rate"]), integer(stream["channels"])
    base = rational(stream["time_base"])
    if not 1 <= rate <= 192000 or not 1 <= channels <= 32 or base <= 0:
        raise ValueError("unsupported audio dimensions")
    payloads, times, trims = [], [], []
    for row in packets:
        payloads.append(digest(row["data_hash"]))
        time = tuple(integer(row[k]) * base for k in ("pts", "dts", "duration"))
        if time[2] <= 0:
            raise ValueError("nonpositive packet duration")
        times.append(time)
        sides = [s for s in row.get("side_data_list", []) if s["side_data_type"] == "Skip Samples"]
        if len(sides) > 1:
            raise ValueError("ambiguous sample trim")
        trim = (integer(sides[0]["skip_samples"]), integer(sides[0]["discard_padding"])) if sides else None
        if trim is not None and any(n < 0 for n in trim):
            raise ValueError("negative sample trim")
        trims.append(trim)
    return ((rate, channels, digest(stream["extradata_hash"])),
            tuple(payloads), tuple(times), tuple(trims))


def read(path, ordinal):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 128 * 1024 * 1024 or ordinal < 0:
        raise ValueError("expected small trusted local input and nonnegative ordinal")
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-select_streams", f"a:{ordinal}",
        "-show_streams", "-show_packets", "-show_data_hash", "sha256",
        "-show_entries", "stream=codec_name,sample_rate,channels,time_base,extradata_hash:"
        "packet=pts,dts,duration,data_hash:packet_side_data=side_data_type,skip_samples,discard_padding",
        "-of", "json", str(path)], timeout=30)
    return parse(json.loads(raw))


def compare(reference, candidate):
    before_header, before_payload, before_time, before_trim = reference
    after_header, after_payload, after_time, after_trim = candidate
    flags = {
        "same_initialization_and_shape": before_header == after_header,
        "same_packet_payloads": before_payload == after_payload,
        "same_packet_times": before_time == after_time,
        "same_reported_sample_trims": before_trim == after_trim,
    }
    def changes(a, b):
        return [i for i in range(max(len(a), len(b)))
                if i >= len(a) or i >= len(b) or a[i] != b[i]]
    return {"matched": all(flags.values()), **flags,
            "reference_packets": len(before_payload), "candidate_packets": len(after_payload),
            "changed_trim_packet_indices": changes(before_trim, after_trim),
            "changed_time_packet_indices": changes(before_time, after_time)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("candidate")
    p.add_argument("--reference-audio-stream", type=int, default=0)
    p.add_argument("--audio-stream", type=int, default=0)
    args = p.parse_args(argv)
    try:
        result = compare(read(args.reference, args.reference_audio_stream),
                         read(args.candidate, args.audio_stream))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ZeroDivisionError,
            subprocess.SubprocessError):
        print(json.dumps({"matched": None, "status": "review_unavailable"}))
        return 2
    print(json.dumps(result, indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
