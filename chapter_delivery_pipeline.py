"""Replay three independent acceptance gates on a synthetic local video."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def run(argv, *, cwd=None, expected=0):
    result = subprocess.run(list(map(str, argv)), cwd=cwd, capture_output=True,
                            encoding="utf-8", timeout=60)
    if result.returncode != expected:
        raise RuntimeError(f"expected exit {expected}, got {result.returncode}: {result.stderr}")
    return result


def replay(batch, pack):
    batch, pack = Path(batch).resolve(), Path(pack).resolve()
    if not (batch/"batchreceipt.py").is_file() or not (pack/"packreceipt/__main__.py").is_file():
        raise ValueError("point to the BatchReceipt and PackReceipt source roots")
    with tempfile.TemporaryDirectory(prefix="chapter-delivery-") as td:
        root = Path(td)
        reference = root/"reference.mkv"
        metadata = root/"chapters.txt"
        metadata.write_text(";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=2000\ntitle=开场\n"
                            "[CHAPTER]\nTIMEBASE=1/1000\nSTART=2000\nEND=4000\ntitle=结尾\n",
                            encoding="utf-8")
        run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=64x64:rate=10:duration=4",
             "-i",metadata,"-map","0:v:0","-map_chapters","1","-an","-c:v","ffv1",reference])
        contract = root/"contract.json"
        contract.write_text(json.dumps({"version":1,"inputs":[{"id":"delivery",
            "artifacts":[{"path":"render.mkv","kind":"nonempty"}]}]}), encoding="utf-8")

        def batch_gate(name, drop=False, extra_source=None):
            stage = root/name
            ff = ["ffmpeg","-v","error","-i",str(reference),"-map","0:v:0",
                  "-map_chapters","-1" if drop else "0","-c","copy","{out}/render.mkv"]
            if extra_source is not None:
                code = ("import shutil,sys,pathlib;"
                        "shutil.copyfile(sys.argv[2],pathlib.Path(sys.argv[1],'render.mkv'));"
                        "pathlib.Path(sys.argv[1],'.unexpected.txt').write_text('synthetic')")
                ff = [sys.executable,"-c",code,"{out}",extra_source]
            p = run([sys.executable,batch/"batchreceipt.py","--contract",contract,
                     "--stage",stage,"--exact-stage","--",*ff], expected=int(extra_source is not None))
            receipt = json.loads(p.stdout)
            assert receipt["producer_exit"] == 0 and receipt["retry_candidates"] == []
            return stage, p.returncode, receipt

        def chapter_gate(stage, expected):
            return run([sys.executable,HERE/"chapter_receipt.py",reference,stage/"render.mkv"],
                       expected=expected).returncode

        def freeze(stage, name):
            receipt = root/(name+".json")
            run([sys.executable,"-m","packreceipt","scan",stage,"--out",receipt],cwd=pack)
            return receipt

        def transfer_gate(receipt, received, name, expected, *, modified=0, added=0):
            report = root/(name+".json")
            proc = run([sys.executable,"-m","packreceipt","verify",receipt,received,
                        "--html",root/(name+".html"),"--json",report],cwd=pack,expected=expected)
            counts = json.loads(report.read_text(encoding="utf-8"))["counts"]
            assert counts["modified"] == modified and counts["added"] == added
            assert counts["removed"] == counts["moved"] == 0
            return proc.returncode

        good, batch_ok, _ = batch_gate("good")
        good_chapter = chapter_gate(good,0)
        approved = freeze(good,"approved")
        received = root/"received"
        shutil.copytree(good,received)
        good_transfer = transfer_gate(approved,received,"good-transfer",0)
        bad, bad_batch, _ = batch_gate("bad",drop=True)
        bad_chapter = chapter_gate(bad,1)
        # A deliberately wrong freeze, to show why a byte receipt is not an
        # editorial approval. This does not freeze or ship any real user data.
        wrong_receipt = freeze(bad,"counterfactual")
        wrong_received = root/"counterfactual-received"
        shutil.copytree(bad,wrong_received)
        bad_transfer = transfer_gate(wrong_receipt,wrong_received,"bad-transfer",0)
        shutil.copyfile(bad/"render.mkv", received/"render.mkv")
        replaced_transfer = transfer_gate(approved,received,"replaced",1,modified=1)
        replaced_chapter = chapter_gate(received,1)
        extra, extra_batch, extra_receipt = batch_gate("extra",extra_source=good/"render.mkv")
        assert extra_receipt["stage_inventory"]["unexpected_files"] == [".unexpected.txt"]
        extra_chapter = chapter_gate(extra,0)
        extra_transfer = transfer_gate(approved,extra,"extra",1,added=1)
        # Independently decode every displayed frame. No audio or copyrighted
        # sources are used, and every variant has identical video frames.
        def pixels(p):
            return subprocess.check_output(["ffmpeg","-v","error","-i",str(p),
                "-map","0:v:0","-pix_fmt","yuv420p","-f","rawvideo","-"], timeout=30)
        reference_pixels = pixels(reference)
        for stage in (good,bad,received,extra):
            assert pixels(stage/"render.mkv") == reference_pixels
        return {
            "decoded_frames_identical": True,
            "rows": [
                {"case":"correct","batch":batch_ok,"chapter":good_chapter,"transfer":good_transfer},
                {"case":"wrong_before_freeze","batch":bad_batch,"chapter":bad_chapter,"transfer":bad_transfer},
                {"case":"changed_after_approval","batch":batch_ok,"chapter":replaced_chapter,"transfer":replaced_transfer},
                {"case":"extra_output","batch":extra_batch,"chapter":extra_chapter,"transfer":extra_transfer},
            ],
            "synthetic": True,
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batchreceipt", required=True, type=Path)
    p.add_argument("--packreceipt", required=True, type=Path)
    args = p.parse_args()
    try:
        result = replay(args.batchreceipt,args.packreceipt)
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as exc:
        p.exit(2,f"Replay failed: {exc}\n")
    print(json.dumps(result,indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
