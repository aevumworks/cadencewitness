"""Offline, disposable HDR acceptance demo using native FFmpeg and libx265."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def call(args, expected=0):
    result = subprocess.run(args, capture_output=True, timeout=45)
    if result.returncode != expected:
        raise RuntimeError(
            f"expected exit {expected}, got {result.returncode}: "
            + result.stderr.decode("utf-8", errors="replace")[-1000:]
        )
    return result.stdout


def encode(path, peak):
    params = (
        "lossless=1:pools=none:frame-threads=1:log-level=error:"
        "repeat-headers=1:colorprim=bt2020:transfer=smpte2084:"
        "colormatrix=bt2020nc:range=limited:"
        f"master-display=G(13250,34500)B(7500,3000)R(34000,16000)"
        f"WP(15635,16450)L({peak},50):max-cll=1000,400"
    )
    call([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
        "-i", "testsrc2=size=64x64:rate=4:duration=1", "-an",
        "-vf", "format=yuv420p10le", "-c:v", "libx265", "-threads",
        "1", "-x265-params", params, str(path),
    ])


def frames(path):
    return hashlib.sha256(call([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
        "-map", "0:v:0", "-pix_fmt", "yuv420p10le", "-f", "rawvideo", "-"
    ])).hexdigest()


def demo():
    if not all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe")):
        raise RuntimeError("FFmpeg and ffprobe are required")
    if b"libx265" not in call(["ffmpeg", "-hide_banner", "-encoders"]):
        raise RuntimeError("FFmpeg with libx265 is required")
    with TemporaryDirectory(prefix="hdr-delivery-demo-") as tmp:
        root = Path(tmp)
        approval = root / "approval"
        received = root / "received"
        contracts = root / "contracts"
        for folder in (approval, received, contracts):
            folder.mkdir()
        source = approval / "original.mkv"
        changed = received / "changed.mkv"
        complete = received / "complete.mkv"
        encode(source, 10000000)
        encode(changed, 40000000)
        shutil.copyfile(source, complete)
        baseline_frames = frames(source)
        if frames(changed) != baseline_frames:
            raise RuntimeError("fixture did not preserve decoded video samples")
        contract = contracts / "approved.json"
        original_sha = sha(source)
        call([
            sys.executable, "-S", "-B", str(ROOT / "hdr_side_data_contract.py"),
            "capture", str(source), "--field", "mastering", "--field",
            "content_light", "--require-approved-sha256", original_sha,
            "--out", str(contract)
        ])
        approvals_archive = root / "archived-original"
        approval.rename(approvals_archive)
        contract_pin = sha(contract)
        manifest = root / "batch.csv"
        rows = [
            ("complete", "approved.json", "complete.mkv", contract_pin),
            ("changed", "approved.json", "changed.mkv", contract_pin),
            ("missing-video", "approved.json", "missing.mkv", contract_pin),
            ("missing-contract", "missing.json", "other.mkv", contract_pin),
        ]
        # Every delivery path must be distinct. Use an additional exact copy
        # to keep the missing-contract case independent of duplicate rejection.
        shutil.copyfile(complete, received / "other.mkv")
        cases = []
        for n, expected, verdicts in [
            (1, 0, {"matches": ["complete"], "differs": [], "unverified": []}),
            (2, 1, {"matches": ["complete"], "differs": ["changed"], "unverified": []}),
            (4, 2, {"matches": ["complete"], "differs": ["changed"],
                    "unverified": ["missing-video", "missing-contract"]}),
        ]:
            with manifest.open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["id", "contract_path", "received_path", "contract_sha256"])
                writer.writerows(rows[:n])
            report = json.loads(call([
                sys.executable, "-S", "-B", str(ROOT / "hdr_side_data_batch.py"),
                str(manifest), str(contracts), str(received), "--contracts",
                "--require-manifest-sha256", sha(manifest)
            ], expected))
            if report["input_ids_by_status"] != verdicts or report["input_count"] != n:
                raise RuntimeError("unexpected receipt classification")
            cases.append({"exit": expected, **verdicts})
        if sha(contract) != contract_pin or sha(approvals_archive / source.name) != original_sha:
            raise RuntimeError("approval bytes changed")
        return {
            "same_decoded_yuv": True,
            "original_removed_from_review_path": not approval.exists(),
            "original_bytes": (approvals_archive / source.name).stat().st_size,
            "contract_bytes": contract.stat().st_size,
            "cases": cases,
            "scope": "selected reported HDR declarations and exact PTS only",
        }


if __name__ == "__main__":
    try:
        print(json.dumps(demo(), indent=2))
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError) as exc:
        print(f"demo unavailable: {exc}", file=sys.stderr)
        raise SystemExit(2)
