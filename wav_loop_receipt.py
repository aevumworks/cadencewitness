"""Compare independently approved WAV sampler loop declarations and PCM."""
import argparse
import json
import struct
from wav_cue_receipt import read_pcm_chunks


def inventory(path, pin=None):
    pcm, chunks = read_pcm_chunks(path, pin, (b"smpl",))
    block = chunks.get(b"smpl")
    loops = []
    if block is not None:
        if len(block) < 36:
            raise ValueError("invalid sampler header")
        count, extra = struct.unpack_from("<II", block, 28)
        if count > 1024 or extra or len(block) != 36 + count * 24:
            raise ValueError("unsupported sampler data")
        seen = set()
        for ident, kind, start, end, fraction, plays in struct.iter_unpack("<6I", block[36:]):
            if ident in seen or kind > 2 or not 0 <= start <= end < pcm["frames"]:
                raise ValueError("unsupported or ambiguous loop")
            seen.add(ident)
            loops.append(dict(id=ident, type=kind, start=start, end=end,
                              fraction=fraction, play_count=plays))
    return {**pcm, "loops": loops}


def review(approved, received, pin):
    a, b = inventory(approved, pin), inventory(received)
    if not a["loops"]:
        raise ValueError("explicit reference loops required")
    shape = all(a[k] == b[k] for k in ("channels", "sample_rate", "frames"))
    samples = a["pcm_sha256"] == b["pcm_sha256"]
    loops = a["loops"] == b["loops"]
    return dict(scope="ordinary_pcm16_sampler_loop_records",
                matches=shape and samples and loops, sample_shape_matches=shape,
                pcm_bytes_match=samples, loop_records_match=loops,
                approved_loops=a["loops"], received_loops=b["loops"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved")
    p.add_argument("received")
    p.add_argument("--require-approved-sha256", required=True)
    a = p.parse_args()
    try:
        r = review(a.approved, a.received, a.require_approved_sha256)
    except (OSError, ValueError, TypeError, struct.error):
        p.exit(2, "WAV loop evidence unavailable\n")
    print(json.dumps(r, sort_keys=True))
    return int(not r["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
