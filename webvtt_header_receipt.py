"""Compare literal standalone WebVTT STYLE/REGION blocks and native cue evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from webvtt_settings_receipt import read, compare

MAX_BYTES = 16 * 1024 * 1024
TIMING = re.compile(r"(?:[0-9]{2,}:)?[0-9]{2}:[0-9]{2}\.[0-9]{3}[ \t]+-->[ \t]+(?:[0-9]{2,}:)?[0-9]{2}:[0-9]{2}\.[0-9]{3}(?:[ \t].*)?")


def declarations(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("source exceeds byte limit")
    lines = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not lines or not re.fullmatch(r"WEBVTT(?:[ \t][^\n]*)?", lines[0]) or "-->" in lines[0]:
        raise ValueError("expected WebVTT signature")
    blocks = []
    block = []
    for line in lines[1:] + [""]:
        if "\x00" in line:
            raise ValueError("NUL in WebVTT")
        if line == "":
            if block:
                blocks.append(block)
                block = []
        else:
            block.append(line)
    # Header metadata on the signature paragraph is outside this literal contract.
    # Refuse it rather than silently dropping legacy REGION declarations.
    if len(lines) < 2 or lines[1] != "":
        raise ValueError("unsupported nonempty signature paragraph")
    result = []
    seen_cue = False
    for b in blocks:
        head = b[0]
        if head == "NOTE" or head.startswith(("NOTE ", "NOTE\t")):
            continue
        if head in ("STYLE", "REGION"):
            if seen_cue or len(b) < 2 or any("-->" in row for row in b[1:]):
                raise ValueError("invalid or late declaration block")
            result.append((head, hashlib.sha256("\n".join(b).encode("utf-8")).hexdigest()))
            continue
        if TIMING.fullmatch(head) or (len(b) > 1 and "-->" not in head and TIMING.fullmatch(b[1])):
            seen_cue = True
            continue
        raise ValueError("unrecognized block")
    if not seen_cue:
        raise ValueError("no cues")
    return result


def snapshot(path):
    if not path.is_file():
        raise ValueError("expected local standalone WebVTT file")
    with path.open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    blocks = declarations(raw)
    with tempfile.TemporaryDirectory() as td:
        copy = Path(td) / "snapshot.vtt"
        copy.write_bytes(raw)
        return blocks, read(copy)


def review(reference, candidate):
    before, cues_before = snapshot(reference)
    after, cues_after = snapshot(candidate)
    # This gate is for approved sources with declared style/region, not for
    # claiming visual equivalence between arbitrary unstyled subtitle files.
    if not before:
        raise ValueError("no approved STYLE/REGION declaration")
    cues = compare(cues_before, cues_after)
    return {"reference_declarations": {kind: sum(t == kind for t, _ in before) for kind in ("STYLE", "REGION")},
            "delivered_declarations": {kind: sum(t == kind for t, _ in after) for kind in ("STYLE", "REGION")},
            "same_literal_declaration_sequence": before == after,
            "cue_receipt": cues,
            "matched": cues["matched"] and before == after}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    a = p.parse_args()
    try:
        report = review(a.reference, a.candidate)
    except (OSError, ValueError, TypeError, AttributeError, ZeroDivisionError,
            subprocess.CalledProcessError, subprocess.TimeoutExpired):
        p.exit(2, "unable to review WebVTT declaration evidence\n")
    print(json.dumps(report, sort_keys=True))
    return int(not report["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
