"""Offline alpha verification of fixed, native APNG decoder outputs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
def run():
    manifest=json.loads((ROOT/"manifest.json").read_bytes())
    for file,digest in manifest["sha256"].items():
        if hashlib.sha256((ROOT/file).read_bytes()).hexdigest()!=digest:raise ValueError("fixture digest")
    results=[]
    for c in manifest["cases"]:
        source=ROOT/c["source"];output=ROOT/c["output"]
        proc=subprocess.run([sys.executable,"-I","-S",str(ROOT/"apng_alpha_receipt.py"),str(source),str(output),
                             "--source-sha256",manifest["sha256"][c["source"]]],capture_output=True)
        report=json.loads(proc.stdout)
        if proc.returncode!=c["code"] or report["changed_alpha"]!=c["changed_alpha"]:
            raise ValueError("receipt mismatch")
        results.append(dict(source=c["source"],output=c["output"],code=proc.returncode,changed_alpha=report["changed_alpha"]))
    return results

if __name__=="__main__":print(json.dumps(run(),indent=2))
