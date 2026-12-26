"""Read-only Matroska attachment inventory comparison (not rendering verification)."""
import argparse
import json
from pathlib import Path
import re
import subprocess

MAX_BYTES = 128 * 1024 * 1024
MAX_ATTACHMENTS = 64


def inventory(payload):
    if "matroska" not in payload["format"]["format_name"].split(","):
        raise ValueError("expected Matroska")
    streams = payload["streams"]
    if not isinstance(streams, list) or len(streams) > MAX_ATTACHMENTS:
        raise ValueError("unsupported attachment count")
    result = {}
    for stream in streams:
        tags = stream["tags"]
        name, mime = tags["filename"], tags["mimetype"]
        size, digest = stream["extradata_size"], stream["extradata_hash"]
        if (not isinstance(name, str) or not name or name in result
                or not isinstance(mime, str) or not mime
                or type(size) is not int or size < 1
                or not isinstance(digest, str)
                or not re.fullmatch(r"SHA256:[0-9a-f]{64}", digest)):
            raise ValueError("ambiguous or unavailable attachment evidence")
        result[name] = {"mimetype": mime, "size": size, "sha256": digest[7:]}
    return result


def probe(path):
    path = Path(path).resolve()
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("expected a small trusted local file")
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "t", "-show_entries",
        "format=format_name:stream=extradata_size,extradata_hash:stream_tags=filename,mimetype",
        "-show_data_hash", "sha256", "-of", "json", str(path)], timeout=30)
    return inventory(json.loads(raw))


def compare(reference, delivered):
    missing = sorted(reference.keys() - delivered.keys())
    extra = sorted(delivered.keys() - reference.keys())
    changed = [{"filename": name, "fields": [key for key in
                ("mimetype", "size", "sha256") if reference[name][key] != delivered[name][key]]}
               for name in sorted(reference.keys() & delivered.keys())
               if reference[name] != delivered[name]]
    return {"matches": not (missing or extra or changed), "missing": missing,
            "unexpected": extra, "changed": changed,
            "reference_count": len(reference), "delivered_count": len(delivered)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("delivered", type=Path)
    args = parser.parse_args(argv)
    try:
        reference, delivered = probe(args.reference), probe(args.delivered)
        if not reference:
            raise ValueError("reference has no attachment evidence")
        report = compare(reference, delivered)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        parser.exit(2, "unable to verify Matroska attachment inventory\n")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
