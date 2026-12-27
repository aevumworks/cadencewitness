"""Read-only batch of explicit Chinese subtitle script delivery contracts."""
import argparse
import json
from pathlib import Path

from subtitle_script_receipt import review_file


def read_plan(path):
    def unique(pairs):
        row = {}
        for key, value in pairs:
            if key in row:
                raise ValueError("duplicate manifest member")
            row[key] = value
        return row
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("manifest exceeds 64 KiB")
    rows = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise ValueError("expected 1 to 64 explicitly declared inputs")
    seen_ids, seen_candidates, plan = set(), set(), []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "contract", "candidate"}:
            raise ValueError("expected id, contract and candidate")
        if any(not isinstance(row[k], str) or not row[k].strip() or len(row[k]) > 4096
               or "\x00" in row[k] for k in row):
            raise ValueError("invalid manifest value")
        ident = row["id"]
        if len(ident) > 128 or ident in seen_ids:
            raise ValueError("duplicate or oversized input ID")
        contract = (path.parent / row["contract"]).resolve()
        candidate = (path.parent / row["candidate"]).resolve()
        if contract.suffix.lower() != ".json" or candidate.suffix.lower() != ".mkv":
            raise ValueError("expected explicit JSON contract and MKV candidate paths")
        if candidate in seen_candidates:
            raise ValueError("duplicate resolved candidate path")
        seen_ids.add(ident)
        seen_candidates.add(candidate)
        plan.append((ident, contract, candidate))
    return plan


def assess(plan, mkvmerge="mkvmerge", mkvextract="mkvextract"):
    rows = [{"id": ident, "receipt": review_file(contract, candidate, mkvmerge, mkvextract)}
            for ident, contract, candidate in plan]
    statuses = {status: [row["id"] for row in rows if row["receipt"]["status"] == status]
                for status in ("matches", "differs", "unverified")}
    status = "unverified" if statuses["unverified"] else "differs" if statuses["differs"] else "matches"
    return {"status": status, "input_count": len(rows), "input_ids_by_status": statuses,
            "inputs": rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--mkvmerge", default="mkvmerge")
    p.add_argument("--mkvextract", default="mkvextract")
    a = p.parse_args(argv)
    try:
        plan = read_plan(a.manifest)
    except (OSError, ValueError, RecursionError, RuntimeError):
        result = {"status": "unverified", "reason": "invalid or unavailable batch manifest",
                  "input_count": 0, "inputs": []}
    else:
        result = assess(plan, a.mkvmerge, a.mkvextract)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return {"matches": 0, "differs": 1, "unverified": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
