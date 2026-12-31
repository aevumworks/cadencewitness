"""Compare decoded frame identities and exact PTS against an approved video."""

import argparse
from fractions import Fraction
import re
from itertools import groupby, zip_longest
import json
from pathlib import Path
import subprocess
import tempfile

from ffprobe_timestamps import integer, probe
from frame_repeats import parse_framehash, report, _frame_row


def read_video(path, ordinal=0, *, autorotate=True):
    points = probe(path, ordinal)
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-protocol_whitelist", "file", "-copyts",
         *([] if autorotate else ["-noautorotate"]), "-i", str(path.resolve()), "-map", f"0:v:{ordinal}", "-an",
         "-fps_mode", "passthrough", "-enc_time_base", "demux",
         "-f", "framehash", "-hash", "sha256", "-"],
        check=True, capture_output=True, text=True,
    )
    hashed_times, keys = parse_framehash(proc.stdout)
    # Refuse a comparison if the decoded output and source PTS grids disagree.
    report(points, hashed_times, keys)
    return points, keys


def compare(reference, candidate):
    before, keys_before = reference
    after, keys_after = candidate
    if not before or not after or len(before) != len(keys_before) or len(after) != len(keys_after):
        raise ValueError("need nonempty, corresponding PTS and hash sequences")
    same_content = keys_before == keys_after
    return _summary(before, after, same_content)


def _summary(before, after, same_content):
    result = {
        "reference_frames": len(before), "candidate_frames": len(after),
        "same_decoded_frame_sequence": same_content,
        "same_exact_pts": before == after,
        "matched": same_content and before == after,
        "shifted_frames": None, "offset_runs": None,
    }
    if not same_content:
        # With insertion/deletion/reordering, frame-index shifts need not
        # refer to corresponding images. Never infer alignment from hashes.
        return result
    offsets = (b - a for a, b in zip(before, after))
    runs, start = [], 0
    for offset, group in groupby(offsets):
        count = sum(1 for _ in group)
        if offset:
            runs.append({"first_frame": start, "last_frame": start + count - 1,
                         "frames": count, "candidate_minus_reference_ms": str(offset)})
        start += count
    result.update(shifted_frames=sum(r["frames"] for r in runs), offset_runs=runs)
    return result



def _stream_keys(times, stream):
    """Validate one seekable native framehash stream and yield each record."""
    bases=[]
    sha256=False
    for line in stream:
        sha256 |= "#hash: SHA256" in line
        if line.startswith("#tb 0: "):
            match=re.fullmatch(r"#tb 0: ([0-9]+/[0-9]+)",line.removesuffix("\n"))
            if match:
                bases.append(match[1])
    if len(bases)!=1 or Fraction(bases[0])<=0 or not sha256:
        raise ValueError("expected one positive time base and SHA256 frame hashes")
    step=1000*Fraction(bases[0])
    stream.seek(0)
    count=0
    for physical in stream:
        for line in physical.splitlines():
            if not line or line.startswith("#"):
                continue
            pts,key=_frame_row(line)
            if count>=len(times):
                raise ValueError("decoded hash grid does not match exact source PTS")
            t=times[count]
            if pts*step.numerator*t.denominator != t.numerator*step.denominator:
                raise ValueError("decoded hash grid does not match exact source PTS")
            count+=1
            yield key
    if not count or count!=len(times):
        raise ValueError("decoded hash grid does not match exact source PTS")


def compare_framehash_streams(before, left, after, right):
    """Compare every hash record; validate both grids even after a mismatch."""
    same=True
    missing=object()
    for a,b in zip_longest(_stream_keys(before,left),_stream_keys(after,right),fillvalue=missing):
        if a!=b:
            same=False
    return _summary(before,after,same)


def _native_hash(path,ordinal,autorotate,stream):
    subprocess.run(
        ["ffmpeg","-v","error","-protocol_whitelist","file","-copyts",
         *([] if autorotate else ["-noautorotate"]),"-i",str(path.resolve()),"-map",f"0:v:{ordinal}","-an",
         "-fps_mode","passthrough","-enc_time_base","demux",
         "-f","framehash","-hash","sha256","-"],
        check=True,stdout=stream,stderr=subprocess.PIPE,text=True)
    stream.seek(0)


def compare_video(reference, candidate, reference_ordinal=0, candidate_ordinal=0, *, autorotate=True):
    """Keep completed native framehash text on scratch, not Python heap."""
    before=probe(reference,reference_ordinal)
    after=probe(candidate,candidate_ordinal)
    with tempfile.TemporaryFile(mode="w+t",encoding="utf-8",newline=None) as left, \
         tempfile.TemporaryFile(mode="w+t",encoding="utf-8",newline=None) as right:
        _native_hash(reference,reference_ordinal,autorotate,left)
        _native_hash(candidate,candidate_ordinal,autorotate,right)
        return compare_framehash_streams(before,left,after,right)



def stream_duration(data):
    """Return the selected video stream's reported duration in exact ms."""
    streams = data.get("streams", [])
    if len(streams) != 1:
        raise ValueError("expected exactly one selected video stream")
    stream = streams[0]
    base = stream.get("time_base")
    if not isinstance(base, str) or not re.fullmatch(r"[0-9]+/[0-9]+", base):
        raise ValueError("missing or invalid video stream time base")
    step = Fraction(base)
    ticks = integer(stream.get("duration_ts"), "video stream duration_ts")
    if step <= 0 or ticks <= 0:
        raise ValueError("nonpositive reported video stream duration")
    return ticks * step * 1000


def read_stream_duration(path, ordinal=0):
    if not path.is_file():
        raise ValueError("expected an existing local media file")
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
         "-select_streams", f"v:{ordinal}", "-show_entries",
         "stream=time_base,duration_ts", "-of", "json", str(path.resolve())],
        text=True, encoding="utf-8",
    )
    return stream_duration(json.loads(raw))


def require_duration(result, before, after):
    return {**result, "reference_stream_duration_ms": str(before),
            "candidate_stream_duration_ms": str(after),
            "same_reported_stream_duration": before == after,
            "matched": result["matched"] and before == after}


def stream_geometry(data):
    """Extract reported pixel dimensions and sample aspect ratio, without rotating."""
    streams = data.get("streams", [])
    if len(streams) != 1:
        raise ValueError("expected exactly one selected video stream")
    stream = streams[0]
    width = integer(stream.get("width"), "video width")
    height = integer(stream.get("height"), "video height")
    sar = stream.get("sample_aspect_ratio")
    if not isinstance(sar, str) or not re.fullmatch(r"[0-9]+:[0-9]+", sar):
        raise ValueError("missing or invalid reported sample aspect ratio")
    num, den = map(int, sar.split(":"))
    if min(width, height, num, den) <= 0:
        raise ValueError("nonpositive reported video geometry")
    ratio = Fraction(num, den)
    return {"width": width, "height": height, "sample_aspect_ratio": str(ratio),
            "derived_aspect_ratio_before_rotation": str(Fraction(width, height) * ratio)}


def read_stream_geometry(path, ordinal=0):
    if not path.is_file():
        raise ValueError("expected an existing local media file")
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
         "-select_streams", f"v:{ordinal}", "-show_entries",
         "stream=width,height,sample_aspect_ratio", "-of", "json", str(path.resolve())],
        text=True, encoding="utf-8",
    )
    return stream_geometry(json.loads(raw))


def require_geometry(result, before, after):
    return {**result, "reference_reported_geometry": before,
            "candidate_reported_geometry": after,
            "same_reported_geometry": before == after,
            "matched": result["matched"] and before == after}

def stream_display_matrix(data):
    """Return exact reported Display Matrix coefficients, or None if absent."""
    streams = data.get("streams", [])
    if len(streams) != 1:
        raise ValueError("expected exactly one selected video stream")
    side_data = streams[0].get("side_data_list", [])
    matrices = [row for row in side_data if row.get("side_data_type") == "Display Matrix"]
    if not matrices:
        return None
    if len(matrices) != 1:
        raise ValueError("multiple reported display matrices")
    raw = matrices[0].get("displaymatrix")
    if not isinstance(raw, str):
        raise ValueError("missing display matrix coefficients")
    rows = raw.strip().splitlines()
    result = []
    if len(rows) != 3:
        raise ValueError("invalid display matrix row count")
    for index, row in enumerate(rows):
        pattern = rf"\s*{index:08x}:\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s*"
        match = re.fullmatch(pattern, row)
        if not match:
            raise ValueError("invalid display matrix row")
        coeffs = [int(part) for part in match.groups()]
        if any(x < -(2**31) or x >= 2**31 for x in coeffs):
            raise ValueError("invalid display matrix coefficient")
        result.append(coeffs)
    return result


def read_display_matrix(path, ordinal=0):
    if not path.is_file():
        raise ValueError("expected an existing local media file")
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
         "-select_streams", f"v:{ordinal}", "-show_entries",
         "stream_side_data=side_data_type,displaymatrix", "-of", "json", str(path.resolve())],
        text=True, encoding="utf-8",
    )
    return stream_display_matrix(json.loads(raw))


def require_display_matrix(result, before, after, stored):
    return {**result, "reference_reported_display_matrix": before,
            "candidate_reported_display_matrix": after,
            "same_reported_display_matrix": before == after,
            "same_noautorotate_frame_sequence": stored["same_decoded_frame_sequence"],
            "same_noautorotate_exact_pts": stored["same_exact_pts"],
            "matched": result["matched"] and before == after}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--reference-video-stream", type=int, default=0,
                        help="zero-based reference video-stream ordinal (default: 0)")
    parser.add_argument("--video-stream", type=int, default=0,
                        help="zero-based candidate video-stream ordinal (default: 0)")
    parser.add_argument("--require-stream-duration", action="store_true",
                        help="also require exact reported video stream duration_ts")
    parser.add_argument("--require-reported-geometry", action="store_true",
                        help="also compare reported pixel dimensions and sample aspect ratio")
    parser.add_argument("--require-display-matrix", action="store_true",
                        help="compare reported matrix coefficients and explain the no-autorotate decode")
    args = parser.parse_args()
    try:
        r, c = args.reference_video_stream, args.video_stream
        if min(r, c) < 0:
            raise ValueError("video stream ordinals must be nonnegative")
        result = compare_video(args.reference,args.candidate,r,c)
        result.update(reference_video_stream=r, candidate_video_stream=c)
        if args.require_stream_duration:
            result = require_duration(result, read_stream_duration(args.reference, r),
                                      read_stream_duration(args.candidate, c))
        if args.require_reported_geometry:
            result = require_geometry(result, read_stream_geometry(args.reference, r),
                                      read_stream_geometry(args.candidate, c))
        if args.require_display_matrix:
            stored = compare_video(args.reference,args.candidate,r,c,autorotate=False)
            result = require_display_matrix(result, read_display_matrix(args.reference, r),
                                            read_display_matrix(args.candidate, c), stored)
    except (OSError, ValueError, TypeError, ZeroDivisionError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
