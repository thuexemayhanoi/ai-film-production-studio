"""Assemble local rendered scenes into one bilingual MP4 with separate SRT files."""
import argparse
import fcntl
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

LANGUAGES = ("vi", "en")
TRACKS = ("vie", "eng")
AUDIO = "48000"
LOUDNESS = "loudnorm=I=-14:TP=-2.2:LRA=11"


def ffmpeg(*args, capture=False):
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-filter_threads", "2", *map(str, args)],
        check=True, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE if capture else None, text=True,
    ).stderr


def probe(path):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path),
    ]))


def input_path(value, base):
    path = (base / value).resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"Expected a local file: {value}")
    return path


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def timestamp(ms):
    seconds, millis = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"


def measured_filter(path, index):
    log = ffmpeg("-i", path, "-map", f"0:a:{index}", "-af",
                 LOUDNESS + ":print_format=json", "-f", "null", "-", capture=True)
    measured = json.loads(re.findall(r'\{[^{}]*\}', log)[-1])
    names = ("input_i", "input_lra", "input_tp", "input_thresh", "target_offset")
    if not all(math.isfinite(float(measured[name])) for name in names):
        raise ValueError(f"Audio track {index} has no measurable dialogue")
    filters = dict(zip(("measured_I", "measured_LRA", "measured_TP", "measured_thresh", "offset"), names))
    stats = ":".join(f"{key}={measured[value]}" for key, value in filters.items())
    return f"{LOUDNESS}:{stats}:linear=true,aresample={AUDIO}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache", type=Path, help="Reuse normalized scenes across episode outputs")
    args = parser.parse_args()
    config = json.loads(args.manifest.read_text(encoding="utf-8"))
    base = args.manifest.resolve().parent
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    output_lock = (output / ".assembly.lock").open("a")
    fcntl.flock(output_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    cache = output / "cache"
    if args.cache and args.cache.resolve() != cache.resolve():
        args.cache.mkdir(parents=True, exist_ok=True)
        cache.symlink_to(args.cache.resolve(), target_is_directory=True)
    cache.mkdir(exist_ok=True)
    cache_lock = (cache / ".cache.lock").open("a")
    scenes = config["scenes"]
    width, height, fps = config["video"]
    if any(type(n) is not int or n <= 0 for n in (width, height, fps)) or width % 2 or height % 2 or fps > 60:
        raise ValueError("Use positive, even video dimensions and an integer frame rate ≤60")
    seconds = [scene["duration_s"] for scene in scenes]
    if any(type(x) is not int or not 30 <= x <= 90 for x in seconds) or not 480 <= sum(seconds) <= 1800:
        raise ValueError("Scenes must run 30–90 seconds and the episode must run 8–30 minutes")
    if len({scene["id"] for scene in scenes}) != len(scenes):
        raise ValueError("Scene IDs must be unique")
    destinations = [output / name for name in ("episode.mp4", "vi.srt", "en.srt", "assembly.json")]
    if any(path.exists() for path in destinations):
        raise ValueError("Episode output already exists. Choose a new directory and pass --cache to reuse scenes.")
    subtitles = {language: [] for language in LANGUAGES}
    version = subprocess.check_output(["ffmpeg", "-version"], text=True)
    recipe = file_hash(Path(__file__))
    hashes = {}
    offset = 0
    validated = []
    for scene in scenes:
        duration = scene["duration_s"]
        visual = input_path(scene["video"], base)
        video_streams = [s for s in probe(visual)["streams"] if s["codec_type"] == "video"]
        if not video_streams:
            raise ValueError(f"Scene {scene['id']} has no video")
        voices = [input_path(scene["voice"][language], base) for language in LANGUAGES]
        for language, voice in zip(LANGUAGES, voices):
            metadata = probe(voice)
            if not any(s["codec_type"] == "audio" for s in metadata["streams"]):
                raise ValueError(f"Scene {scene['id']} has no {language} audio")
            if float(metadata["format"]["duration"]) > duration + 0.03:
                raise ValueError(f"Scene {scene['id']} would cut off {language} audio")
            previous = 0
            for start, end, line in scene["cues"][language]:
                if not (type(start) is type(end) is int and previous <= start < end <= duration * 1000):
                    raise ValueError(f"Invalid {language} subtitle time in {scene['id']}")
                if not isinstance(line, str) or not line.strip() or "\n\n" in line:
                    raise ValueError(f"Invalid {language} subtitle text in {scene['id']}")
                subtitles[language].append((offset + start, offset + end, line.strip()))
                previous = end
        offset += duration * 1000
        for path in [visual, *voices]:
            if path not in hashes:
                hashes[path] = file_hash(path)
        key = hashlib.sha256(json.dumps(
            [recipe, version, width, height, fps, duration, *(hashes[p] for p in [visual, *voices])]
        ).encode()).hexdigest()
        validated.append((scene["id"], duration, visual, voices, key))

    cached = []
    reused = 0
    fcntl.flock(cache_lock, fcntl.LOCK_EX)
    for scene_id, duration, visual, voices, key in validated:
        target = cache / f"{key}.mkv"
        seal = cache / f"{key}.sha256"
        if target.is_file() and seal.is_file() and file_hash(target) == seal.read_text().strip():
            reused += 1
        else:
            partial = target.with_suffix(".partial.mkv")
            vf = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                  f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},"
                  f"tpad=stop_mode=clone:stop_duration={duration},format=yuv420p")
            af = f"aresample={AUDIO},apad=whole_dur={duration}"
            ffmpeg("-loglevel", "error", "-y", "-i", visual, "-i", voices[0], "-i", voices[1],
                   "-map", "0:v:0", "-map", "1:a:0", "-map", "2:a:0", "-vf", vf,
                   "-af", af, "-t", duration, "-c:v", "libx264", "-preset", "veryfast",
                   "-threads:v", "2", "-color_primaries", "bt709", "-color_trc", "bt709",
                   "-colorspace", "bt709", "-c:a", "pcm_s16le", "-ac", "2", partial)
            digest = file_hash(partial)
            partial.replace(target)
            stamp = seal.with_suffix(".partial.sha256")
            stamp.write_text(digest + "\n")
            stamp.replace(seal)
        cached.append(target)
        print(f"{scene_id} {key}", flush=True)

    fcntl.flock(cache_lock, fcntl.LOCK_UN)
    concat = output / "scenes.ffconcat"
    concat.write_text("ffconcat version 1.0\n" + "".join(
        f"file cache/{path.name}\nduration {row[1]}\n" for path, row in zip(cached, validated)
    ))
    joined = output / "joined.partial.mkv"
    ffmpeg("-loglevel", "error", "-y", "-f", "concat", "-safe", "1", "-i", concat, "-map", "0", "-c", "copy", joined)
    for language in LANGUAGES:
        if not subtitles[language]:
            raise ValueError(f"Missing subtitles: {language}")
        (output / f"{language}.partial.srt").write_text("\n".join(
            f"{i}\n{timestamp(start)} --> {timestamp(end)}\n{line}\n"
            for i, (start, end, line) in enumerate(subtitles[language], 1)
        ), encoding="utf-8")

    master = output / "episode.partial.mp4"
    filters = [measured_filter(joined, index) for index in range(len(LANGUAGES))]
    ffmpeg("-loglevel", "error", "-y", "-i", joined, "-i", output / "vi.partial.srt",
           "-i", output / "en.partial.srt", "-map", "0:v:0", "-map", "0:a:0", "-map",
           "0:a:1", "-map", "1:s", "-map", "2:s", "-filter:a:0", filters[0], "-filter:a:1",
           filters[1], "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text",
           "-metadata:s:a:0", f"language={TRACKS[0]}", "-metadata:s:a:1", f"language={TRACKS[1]}",
           "-metadata:s:s:0", f"language={TRACKS[0]}", "-metadata:s:s:1", f"language={TRACKS[1]}",
           "-disposition:a:0", "default", "-disposition:a:1", "0",
           "-disposition:s:0", "0", "-disposition:s:1", "0",
           "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-movflags", "+faststart", master)
    metadata = probe(master)
    if [(s["codec_type"], s.get("tags", {}).get("language")) for s in metadata["streams"]][1:] != [
        ("audio", "vie"), ("audio", "eng"), ("subtitle", "vie"), ("subtitle", "eng"),
    ]:
        raise ValueError("Missing bilingual stream metadata")
    if abs(float(metadata["format"]["duration"]) - sum(seconds)) > 0.15:
        raise ValueError("Master duration differs from scene manifest")
    ffmpeg("-v", "error", "-xerror", "-i", master, "-map", "0:v", "-map", "0:a", "-f", "null", "-")
    qa = {"status": "PASS", "duration_s": sum(seconds), "scene_count": len(scenes),
          "cache_hits": reused, "sha256": file_hash(master), "streams": metadata["streams"]}
    master.replace(destinations[0])
    for language, path in zip(LANGUAGES, destinations[1:3]):
        (output / f"{language}.partial.srt").replace(path)
    destinations[3].write_text(json.dumps(qa, indent=2) + "\n", encoding="utf-8")
    joined.unlink()


if __name__ == "__main__":
    main()
