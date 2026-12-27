"""Original silent SubRip fixtures: legacy language vs explicitly declared script."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from subtitle_role_receipt import read_candidate, receipt
from subtitle_receipt import read_subtitles


LABELS = ("zh-Hans", "zh-Hant")
WORDS = ("请打开灯。", "請打開燈。")
DEFAULTS = (True, False)


def script_status(observed):
    """Explicit script-specific contract; no inference from legacy codes."""
    if len(observed) != len(LABELS) or any(label is None for label in observed):
        return "unverified"
    return "matches" if tuple(observed) == LABELS else "differs"


def run(*args):
    return subprocess.check_output(list(map(str, args)), text=True, encoding="utf-8",
                                   timeout=30)


def replay(mkvmerge, mkvextract):
    with TemporaryDirectory(prefix="subtitle-script-") as tmp:
        root = Path(tmp)
        refs = [root / "hans.srt", root / "hant.srt"]
        for path, word in zip(refs, WORDS):
            path.write_text(f"1\n00:00:00,000 --> 00:00:01,000\n{word}\n\n", encoding="utf-8")
        reference = [read_subtitles(p) for p in refs]
        approved = [(ref, "chi", default, False) for ref, default in zip(reference, DEFAULTS)]
        cases = {}
        for name, order, labels, legacy_only in (
                ("correct", (0, 1), LABELS, False),
                ("swapped", (0, 1), LABELS[::-1], False),
                ("reordered", (1, 0), LABELS, False),
                ("legacy_only", (0, 1), LABELS, True)):
            folder = root / name
            folder.mkdir()
            out = folder / "candidate.mkv"
            args = [mkvmerge, "-q"]
            if legacy_only:
                args.append("--disable-language-ietf")
            args += ["-o", out]
            for i in order:
                args += ["--language", "0:" + labels[i], "--default-track-flag",
                         "0:" + str(int(DEFAULTS[i])), refs[i]]
            run(*args)
            old = receipt(approved, read_candidate(out))
            tracks = json.loads(run(mkvmerge, "-J", out))["tracks"]
            if len(tracks) != 2 or any(t["type"] != "subtitles" for t in tracks):
                raise RuntimeError("expected exactly two subtitle-only native tracks")
            # Bind MKVToolNix metadata by extracting each identified track ID.
            # Never assume that its ID equals ffprobe's stream ordinal.
            modern = [None, None]
            legacy = [None, None]
            flags = [None, None]
            ids = [None, None]
            for t in tracks:
                extract = folder / f"track-{t['id']}.srt"
                run(mkvextract, out, "tracks", f"{t['id']}:{extract}")
                cue = read_subtitles(extract)
                identity = [i for i, ref in enumerate(reference) if ref == cue]
                if len(identity) != 1 or ids[identity[0]] is not None:
                    raise RuntimeError("extracted cue identity unavailable or ambiguous")
                i = identity[0]
                prop = t["properties"]
                ids[i] = t["id"]
                modern[i] = prop.get("language_ietf")
                legacy[i] = prop.get("language")
                flags[i] = [prop.get("default_track"), prop.get("forced_track")]
            if None in ids or flags != [[True, False], [False, False]] or old["status"] != "matches":
                raise RuntimeError("native cue/default/forced control failed")
            cases[name] = {
                "ffprobe_role_receipt": old["status"],
                "ffprobe_matching_ordinals": old["matching_candidate_ordinals"],
                "mkvextract_track_ids_by_cue": ids,
                "mkvmerge_legacy_by_cue": legacy,
                "mkvmerge_bcp47_by_cue": modern,
                "mkvmerge_default_forced_by_cue": flags,
                "script_specific_receipt": script_status(modern),
            }
        want = {"correct": "matches", "swapped": "differs",
                "reordered": "matches", "legacy_only": "unverified"}
        if any(cases[name]["script_specific_receipt"] != expected for name, expected in want.items()):
            raise RuntimeError("native script declaration matrix differs")
        return {"mkvmerge": run(mkvmerge, "--version").strip(),
                "ffprobe": run("ffprobe", "-version").splitlines()[0],
                "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mkvmerge", default="mkvmerge")
    parser.add_argument("--mkvextract", default="mkvextract")
    a = parser.parse_args()
    print(json.dumps(replay(a.mkvmerge, a.mkvextract), indent=2, sort_keys=True))
