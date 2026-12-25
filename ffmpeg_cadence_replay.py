"""Synthetic silent video replay: average cadence and packet count versus decode."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from timeline_receipt import read_video, compare


def probe_metadata(path, ignore_editlist=False):
    args = ["ffprobe", "-v", "error"]
    if ignore_editlist:
        args += ["-ignore_editlist", "1"]
    args += ["-select_streams", "v:0", "-count_frames", "-count_packets",
             "-show_entries", "stream=avg_frame_rate,r_frame_rate,nb_frames,nb_read_frames,nb_read_packets,time_base,duration_ts:format=duration",
             "-of", "json", str(path)]
    data = json.loads(subprocess.check_output(args, text=True))
    return {**data["streams"][0], "format_duration": data["format"]["duration"]}


def last_packet(path):
    data = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "packet=pts,duration,flags", "-of", "json", str(path)], text=True))
    return data["packets"][-1]


def create(output, irregular):
    expr = r"settb=1/1000,setpts=N*40-20*mod(N\,2)" if irregular else "settb=1/1000,setpts=N*40"
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
            "-i", "testsrc2=size=160x96:rate=25:duration=1", "-vf", expr,
            "-an", "-fps_mode", "passthrough", "-enc_time_base", "1:1000",
            "-c:v", "libx264", "-qp", "0", "-bf", "0", "-threads", "1"]
    if output.suffix == ".mp4":
        args += ["-video_track_timescale", "1000"]
    subprocess.run([*args, str(output)], check=True)


def run():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        observations, videos = {}, {}
        for kind in ("constant", "irregular"):
            for ext in ("mp4", "mkv"):
                name = f"{kind}.{ext}"
                path = root / name
                create(path, kind == "irregular")
                timestamps, keys = read_video(path)
                videos[name] = (timestamps, keys)
                gaps = [r - l for l, r in zip(timestamps, timestamps[1:])]
                observations[name] = {"metadata": probe_metadata(path),
                                      "decoded_frames": len(timestamps),
                                      "first_pts": str(timestamps[0]), "last_pts": str(timestamps[-1]),
                                      "gap_histogram_ms": dict(Counter(map(str, gaps))),
                                      "gaps_over_50ms": sum(g > 50 for g in gaps)}
                if ext == "mp4":
                    observations[name]["last_packet"] = last_packet(path)
                    observations[name]["ignore_editlist_diagnostic"] = probe_metadata(path, True)
        a, b = videos["constant.mkv"], videos["irregular.mkv"]
        timing = compare(a, b)
        rate = [str(Fraction(1000 * (len(t)-1), t[-1]-t[0])) for t, _ in [a, b]]
        container = compare(a, videos["constant.mp4"])
        return {"ffmpeg_version": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
                "observations": observations, "mkv_pts_mean_rate": rate,
                "mkv_timeline_receipt": timing, "constant_mkv_to_mp4_receipt": container}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
