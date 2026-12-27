"""Actual FFmpeg stream copy and explicit restoration of approved subtitle labels."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from subtitle_script_replay import DEFAULTS, LABELS, WORDS, inspect_case, run
from subtitle_receipt import read_subtitles


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def replay(mkvmerge, mkvextract, mkvpropedit):
    with TemporaryDirectory(prefix="subtitle-script-remux-") as tmp:
        root = Path(tmp)
        refs = [root / "hans.srt", root / "hant.srt"]
        for path, word in zip(refs, WORDS):
            path.write_text(f"1\n00:00:00,000 --> 00:00:01,000\n{word}\n\n", encoding="utf-8")
        reference = [read_subtitles(p) for p in refs]
        approved = [(ref, "chi", default, False) for ref, default in zip(reference, DEFAULTS)]
        files = {name: root / (name + ".mkv") for name in ("original", "ffmpeg_copy", "restored_copy")}
        run(mkvmerge, "-q", "-o", files["original"],
            "--language", "0:zh-Hans", "--default-track-flag", "0:1", refs[0],
            "--language", "0:zh-Hant", "--default-track-flag", "0:0", refs[1])
        before_original = sha(files["original"])
        def inspect(name):
            output = root / name
            output.mkdir()
            return inspect_case(mkvmerge, mkvextract, files[name], output, reference, approved)
        cases = {"original": inspect("original")}
        if cases["original"]["script_specific_receipt"] != "matches":
            raise RuntimeError("original approval unavailable")
        run("ffmpeg", "-v", "error", "-i", files["original"], "-map", "0:s",
            "-c", "copy", "-default_mode", "passthrough", files["ffmpeg_copy"])
        cases["ffmpeg_copy"] = inspect("ffmpeg_copy")
        before_copy = sha(files["ffmpeg_copy"])
        # Work only on a new fictional file. Each track is bound by
        # extracted cue identity; the approved label is not inferred.
        shutil.copyfile(files["ffmpeg_copy"], files["restored_copy"])
        tracks = json.loads(run(mkvmerge, "-J", files["restored_copy"]))["tracks"]
        ids = [track["id"] for track in tracks if track["type"] == "subtitles"]
        observed = cases["ffmpeg_copy"]["mkvextract_track_ids_by_cue"]
        if len(ids) != 2 or set(ids) != set(observed):
            raise RuntimeError("restoration track scope ambiguous")
        args = [mkvpropedit, files["restored_copy"]]
        for track_id, label in zip(observed, LABELS):
            args += ["--edit", f"track:s{ids.index(track_id)+1}", "--set", f"language={label}"]
        run(*args)
        cases["restored_copy"] = inspect("restored_copy")
        if cases["restored_copy"]["script_specific_receipt"] != "matches":
            raise RuntimeError("explicitly approved declaration restoration failed")
        return {"mkvmerge": run(mkvmerge, "--version").strip(),
                "mkvpropedit": run(mkvpropedit, "--version").strip(),
                "ffprobe": run("ffprobe", "-version").splitlines()[0],
                "ffmpeg": run("ffmpeg", "-version").splitlines()[0],
                "cases": cases,
                "original_unchanged": sha(files["original"]) == before_original,
                "stream_copy_unchanged": sha(files["ffmpeg_copy"]) == before_copy}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mkvmerge", default="mkvmerge")
    p.add_argument("--mkvextract", default="mkvextract")
    p.add_argument("--mkvpropedit", default="mkvpropedit")
    args = p.parse_args()
    result = replay(args.mkvmerge, args.mkvextract, args.mkvpropedit)
    print(json.dumps(result, indent=2, sort_keys=True))
