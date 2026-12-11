"""Check the two independent audio tracks, subtitle files and MP4 layout."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess


def atoms(path):
    with path.open("rb") as stream:
        end = path.stat().st_size
        while stream.tell() + 8 <= end:
            start = stream.tell()
            size, name = struct.unpack(">I4s", stream.read(8))
            if size == 1:
                size, = struct.unpack(">Q", stream.read(8))
            if not size:
                size = end - start
            if size < stream.tell() - start or start + size > end:
                raise ValueError("Invalid top-level MP4 box")
            yield name.decode("ascii")
            stream.seek(start + size)


def milliseconds(value):
    h, m, s, ms = map(int, re.split(r"[:,]", value))
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def subtitles(path, duration):
    previous = 0
    cues = path.read_text(encoding="utf-8").strip().split("\n\n")
    for number, cue in enumerate(cues, 1):
        index, times, text = cue.split("\n", 2)
        start, end = map(milliseconds, times.split(" --> "))
        if int(index) != number or not (previous <= start < end <= duration * 1000) or not text.strip():
            raise ValueError(f"Invalid SRT cue {number} in {path}")
        previous = end
    return len(cues)


def loudness(path, track):
    result = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostdin", "-filter_threads", "1", "-i", str(path),
        "-map", f"0:a:{track}", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-",
    ], stderr=subprocess.PIPE, text=True, check=True)
    data = json.loads(re.findall(r"\{[^{}]*\}", result.stderr)[-1])
    return {"lufs": float(data["input_i"]), "dbtp": float(data["input_tp"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    master = root / "episode.mp4"
    data = json.loads((root / "assembly.json").read_text())
    video, vi, en, sub_vi, sub_en = data["streams"]
    layout = list(atoms(master))
    counts = {lang: subtitles(root / f"{lang}.srt", data["duration_s"]) for lang in ("vi", "en")}
    measurements = {lang: loudness(master, index) for index, lang in enumerate(("vi", "en"))}
    checks = {
        "h264_yuv420p": video["codec_name"] == "h264" and video["pix_fmt"] == "yuv420p",
        "all_bt709": all(video.get(key) == "bt709" for key in ("color_space", "color_transfer", "color_primaries")),
        "faststart": layout.index("moov") < layout.index("mdat"),
        "two_stereo_aac": all(s["codec_name"] == "aac" and s["sample_rate"] == "48000" and s["channels"] == 2 for s in (vi, en)),
        "two_soft_subtitles": all(s["codec_name"] == "mov_text" for s in (sub_vi, sub_en)),
        "loudness": all(abs(item["lufs"] + 14) <= 0.5 and item["dbtp"] <= -1.5 for item in measurements.values()),
    }
    print(json.dumps({"status": "PASS" if all(checks.values()) else "FAIL",
                      "checks": checks, "cues": counts, "audio": measurements}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
