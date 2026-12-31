"""Compare PCM16 WAV payload and declared BWF sample origin separately."""
import argparse
from fractions import Fraction
import hashlib
import json
import re
from pathlib import Path
import struct

MAX_BYTES = 64 * 1024 * 1024
MAX_CHUNKS = 4096


def read(path, approved_sha256=None):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("WAV exceeds 64 MiB")
    if approved_sha256 is not None and (not isinstance(approved_sha256,str) or not re.fullmatch(r'[0-9a-f]{64}',approved_sha256) or hashlib.sha256(raw).hexdigest()!=approved_sha256):
        raise ValueError("approved WAV digest mismatch")
    if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError("only ordinary RIFF/WAVE is supported")
    if struct.unpack_from("<I", raw, 4)[0] + 8 != len(raw):
        raise ValueError("RIFF size mismatch")
    chunks = {}
    pos = 12
    n = 0
    while pos < len(raw):
        n += 1
        if n > MAX_CHUNKS or pos + 8 > len(raw):
            raise ValueError("too many or truncated chunks")
        kind, length = struct.unpack_from("<4sI", raw, pos)
        start = pos + 8
        end = start + length
        pos = end + (length & 1)
        if pos > len(raw):
            raise ValueError("truncated chunk or padding")
        if kind in (b"fmt ", b"data", b"bext"):
            if kind in chunks:
                raise ValueError("duplicate format, data, or bext chunk")
            chunks[kind] = memoryview(raw)[start:end]
    fmt, data = chunks.get(b"fmt "), chunks.get(b"data")
    if fmt is None or data is None or len(fmt) not in (16, 18, 40):
        raise ValueError("require one supported PCM format and data chunk")
    code, channels, rate, bytes_per_second, align, bits = struct.unpack_from("<HHIIHH", fmt)
    mask = None
    if code == 0xFFFE and len(fmt) == 40:
        extension, valid_bits, mask = struct.unpack_from("<HHI", fmt, 16)
        valid_format = (extension == 22 and valid_bits == 16 and
                        bytes(fmt[24:40]) == bytes.fromhex("0100000000001000800000aa00389b71"))
    else:
        valid_format = code == 1 and len(fmt) in (16, 18)
    if (not valid_format or channels not in (1, 2) or not 8000 <= rate <= 192000 or bits != 16
            or align != 2 * channels or bytes_per_second != rate * align
            or (len(fmt) == 18 and struct.unpack_from("<H", fmt, 16)[0] != 0)
            or len(data) % align):
        raise ValueError("require mono/stereo little-endian PCM16 with complete frames")
    bext = chunks.get(b"bext")
    reference = None
    if bext is not None:
        if len(bext) < 602:
            raise ValueError("truncated BWF bext fixed portion")
        if struct.unpack_from('<H',bext,346)[0] not in (0,1,2):
            raise ValueError("unsupported BWF bext version")
        reference = struct.unpack_from("<Q", bext, 338)[0]
    return {"channels": channels, "channel_mask": mask, "sample_rate": rate, "frames": len(data)//align,
            "pcm_sha256": hashlib.sha256(data).hexdigest(),
            "time_reference_samples": reference,
            "declared_seconds": None if reference is None else str(Fraction(reference, rate))}


def compare(reference, candidate, approved_sha256=None):
    a, b = read(reference, approved_sha256), read(candidate)
    fields = ("channels", "sample_rate", "frames", "pcm_sha256")
    payload_match = all(a[k] == b[k] for k in fields)
    va, vb = a["time_reference_samples"], b["time_reference_samples"]
    delta = None
    if va is None or vb is None:
        origin_state = "unknown"
    elif a["sample_rate"] != b["sample_rate"]:
        origin_state = "different_sample_rates"
    else:
        delta = vb-va
        origin_state = "same" if delta == 0 else "changed"
    return {"reference": a, "candidate": b, "pcm_matches": payload_match,
            "origin_state": origin_state, "sample_delta": delta,
            "seconds_delta_if_common_origin": None if delta is None else str(Fraction(delta, a["sample_rate"])),
            "matched": payload_match and origin_state == "same"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--require-approved-sha256",help="exact digest of the independently approved reference")
    args = p.parse_args()
    try:
        result = compare(args.reference, args.candidate, args.require_approved_sha256)
    except (ValueError, OSError, struct.error) as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
