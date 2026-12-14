"""Plan and render a serial project with restartable local shot production."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
from multiprocessing import get_context
from pathlib import Path
import re
import resource
import subprocess
import tempfile
from time import perf_counter

from .plan import build_plan


def write_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
            stream.flush()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def hash_data(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def file_lock(path, *, exclusive_run=False):
    with path.open("a") as stream:
        try:
            mode = fcntl.LOCK_EX | (fcntl.LOCK_NB if exclusive_run else 0)
            fcntl.flock(stream, mode)
        except BlockingIOError as error:
            raise ValueError(f"Đang có một tiến trình render tại {path.parent}") from error
        yield


def command(*args):
    result = subprocess.run(args, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, errors="replace")
    if result.returncode != 0:
        raise ValueError(f"{args[0]} trả mã {result.returncode}: {result.stderr[-1800:].strip()}")
    return result


def probe(path, *, strict_container=False):
    options = ("-f", "mov", "-protocol_whitelist", "file") if strict_container else ()
    return json.loads(command("ffprobe", "-v", "error", *options, "-show_streams", "-show_format",
                              "-of", "json", str(path)).stdout)


def approved_clip(project_dir, record):
    if not isinstance(record, dict) or record.get("commercial_use") is not True:
        raise ValueError("external_clip cần khai báo quyền sử dụng thương mại")
    for field in ("path", "sha256", "source", "license"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            raise ValueError(f"external_clip thiếu {field}")
    relative = Path(record["path"])
    path = (project_dir / relative).resolve()
    if (relative.is_absolute() or not path.is_relative_to(project_dir) or path.suffix != ".mp4"
            or not path.is_file()):
        raise ValueError("external_clip phải là MP4 trong thư mục dự án")
    if hash_file(path) != record["sha256"].lower():
        raise ValueError(f"SHA-256 không khớp: {relative}")
    return path


def authored_cues(shot):
    cues = []
    for index, cue in enumerate(shot["dialogue"]):
        next_start = (shot["dialogue"][index + 1]["at_s"] if index + 1 < len(shot["dialogue"])
                      else shot["duration_s"])
        guess = max(1, len(cue["text"].split()) / 2.5)
        end = min(next_start, cue["at_s"] + cue.get("duration_s", guess))
        cues.append({**cue, "end_s": end})
    return cues


def import_clip(path, shot, settings, output):
    streams = probe(path, strict_container=True)["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    if not video or video.get("disposition", {}).get("attached_pic"):
        raise ValueError(f"MP4 thiếu luồng video: {shot['id']}")
    duration = shot["duration_s"]
    source_duration = float(video.get("duration", "0"))
    if not math.isfinite(source_duration) or source_duration + 1 / settings["fps"] < duration:
        raise ValueError(f"MP4 ngắn hơn thời lượng storyboard: {shot['id']}")
    has_audio = any(stream["codec_type"] == "audio" for stream in streams)
    if shot["dialogue"] and not has_audio:
        raise ValueError(f"Cảnh có thoại nhưng MP4 thiếu audio: {shot['id']}")
    width, height, fps = (settings[key] for key in ("width", "height", "fps"))
    video_filter = (f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease:"
                    "force_divisible_by=2:out_color_matrix=bt709,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
                    f"tpad=stop_mode=clone:stop_duration=1,trim=duration={duration},setpts=PTS-STARTPTS")
    secondary = () if has_audio else ("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo")
    command(
        "ffmpeg", "-nostdin", "-v", "error", "-filter_threads", "1", "-threads", "1",
        "-f", "mov", "-protocol_whitelist", "file", "-i", str(path), *secondary,
        "-map", "0:v:0", "-map", "0:a:0" if has_audio else "1:a:0", "-vf", video_filter,
        "-af", f"aresample=48000:async=1:first_pts=0,apad,atrim=duration={duration}",
        "-t", str(duration), "-c:v", "libx264", "-threads", str(settings["threads"]),
        "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-video_track_timescale",
        str(settings["fps"] * 1000), "-map_metadata", "-1", "-movflags", "+faststart+write_colr", str(output))
    return authored_cues(shot)


def check_shape(path, duration, settings, *, subtitles=None):
    payload = probe(path)
    streams = payload["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), {})
    audio = next((s for s in streams if s["codec_type"] == "audio"), {})
    fps = settings["fps"]
    checks = {
        "h264": video.get("codec_name") == "h264",
        "yuv420p": video.get("pix_fmt") == "yuv420p",
        "bt709": all(video.get(field) == "bt709"
                     for field in ("color_space", "color_transfer", "color_primaries")),
        "dimensions": (video.get("width"), video.get("height")) ==
                      (settings["width"], settings["height"]),
        "frame_count": int(video.get("nb_frames", 0)) == duration * fps,
        "aac_stereo_48k": (audio.get("codec_name"), audio.get("sample_rate"), audio.get("channels"))
                          == ("aac", "48000", 2),
        "duration": abs(float(payload["format"]["duration"]) - duration) <= 1 / fps + 0.03,
    }
    if subtitles is not None:
        count = sum(s.get("codec_name") == "mov_text" for s in streams)
        checks["subtitle_track"] = count == int(subtitles)
    if not all(checks.values()):
        raise ValueError(f"QA định dạng {path.name}: {', '.join(k for k, ok in checks.items() if not ok)}")
    return checks


def verify_cues(shot, timings):
    if len(timings) != len(shot["dialogue"]):
        raise ValueError(f"Thiếu cue thoại {shot['id']}")
    previous_end = 0
    for expected, actual in zip(shot["dialogue"], timings):
        if (actual["text"] != expected["text"] or actual["who"] != expected["who"]
                or not previous_end <= actual["at_s"] < actual["end_s"] <= shot["duration_s"]
                or abs(actual["at_s"] - expected["at_s"]) > 0.02):
            raise ValueError(f"Cue thoại sai thời gian hoặc nhân vật: {shot['id']}")
        previous_end = actual["end_s"]


def render_cached(episode, shot, library, settings, fingerprints, cache_dir, project_dir, config):
    from . import cpu

    start = perf_counter()
    clip = approved_clip(project_dir, shot["external_clip"]) if "external_clip" in shot else None
    people = set(shot["cast"]) | {cue["who"] for cue in shot["dialogue"]}
    used_library = {"characters": {name: library["characters"][name] for name in people},
                    "location": library["locations"][shot["location"]],
                    "motion": library["motions"][shot["motion"]]}
    key_data = {"shot": {k: v for k, v in shot.items() if k not in {"start_s", "end_s"}},
                "episode": {"id": episode["id"], "title": episode["title"]},
                "library": used_library, "settings": settings, "versions": fingerprints,
                "clip": shot.get("external_clip", {}).get("sha256")}
    backdrop_key = None
    if config and not clip:
        from . import comfy

        backdrop_key = comfy.backdrop_key(shot, episode, library, config, settings)
        key_data["backdrop"] = backdrop_key
    key = hash_data(key_data)
    folder = cache_dir / key[:2]
    folder.mkdir(parents=True, exist_ok=True)
    output, metadata = folder / f"{key}.mp4", folder / f"{key}.json"
    with file_lock(folder / f"{key}.lock"):
        if output.is_file() and metadata.is_file():
            try:
                record = json.loads(metadata.read_text())
                if (record["cache_key"] == key and record["sha256"] == hash_file(output)):
                    verify_cues(shot, record["timings"])
                    return {**record, "file": output, "cache_hit": True,
                            "seconds": round(perf_counter() - start, 3)}
            except (OSError, ValueError, KeyError, TypeError):
                pass
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            work = Path(temp)
            candidate = work / "shot.mp4"
            shot_settings = {**settings, "project_dir": project_dir}
            if backdrop_key:
                backdrops = cache_dir / "backdrops"
                backdrops.mkdir(exist_ok=True)
                backdrop = backdrops / f"{backdrop_key}.png"
                with file_lock(backdrops / f"{backdrop_key}.lock"):
                    receipt = backdrop.with_suffix(".json")
                    try:
                        valid = json.loads(receipt.read_text())["sha256"] == hash_file(backdrop)
                    except (OSError, ValueError, KeyError):
                        valid = False
                    if not valid:
                        rendered = work / "backdrop.png"
                        comfy.render_backdrop(shot, episode, library, rendered, config, settings)
                        rendered.replace(backdrop)
                        write_json(receipt, {"sha256": hash_file(backdrop)})
                shot_settings["background_path"] = backdrop
            if clip:
                timings = import_clip(clip, shot, settings, candidate)
            else:
                timings = cpu.render_shot(shot, episode, library, candidate, shot_settings)
            verify_cues(shot, timings)
            check_shape(candidate, shot["duration_s"], settings)
            record = {"shot": shot["id"], "cache_key": key, "sha256": hash_file(candidate),
                      "timings": timings, "duration_s": shot["duration_s"]}
            candidate.replace(output)
            write_json(metadata, record)
        return {**record, "file": output, "cache_hit": False,
                "seconds": round(perf_counter() - start, 3)}


def srt_time(seconds):
    ms = round(seconds * 1000)
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    whole, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole:02d},{ms:03d}"


def measure_loudness(*input_args):
    report = command("ffmpeg", "-nostdin", "-hide_banner", "-nostats", *input_args,
                     "-vn", "-sn", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                     "-f", "null", "-").stderr
    for block in reversed(re.findall(r"\{[^{}]+\}", report)):
        data = json.loads(block)
        if "input_i" in data:
            return data
    raise ValueError("FFmpeg không trả số đo loudnorm")


def append_audio(path, duration, stream):
    samples = duration * 48000
    result = subprocess.run(
        ("ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0",
         "-af", f"aresample=48000:async=1:first_pts=0,apad,atrim=end_sample={samples}",
         "-f", "s16le", "-ar", "48000", "-ac", "2", "-"), stdout=stream,
        stderr=subprocess.PIPE, check=False)
    if result.returncode != 0:
        raise ValueError(f"Không giải mã được audio của {path.name}: {result.stderr.decode(errors='replace')}")


def make_master(episodes, results, destination, settings, library):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        work = Path(temp)
        playlist, picture, sound = work / "shots.ffconcat", work / "picture.mp4", work / "sound.pcm"
        cue_lines = []
        concat_lines = ["ffconcat version 1.0"]
        offset = 0
        with sound.open("wb") as stream:
            for episode in episodes:
                for shot in episode["shots"]:
                    result = results[shot["id"]]
                    clip_name = f"shot-{shot['id']}.mp4"
                    (work / clip_name).symlink_to(result["file"])
                    concat_lines += [f"file {clip_name}", f"duration {shot['duration_s']}"]
                    append_audio(result["file"], shot["duration_s"], stream)
                    for cue in result["timings"]:
                        text = " ".join(cue["text"].split())
                        name = " ".join(library["characters"][cue["who"]]["name"].split())
                        cue_lines.append(f"{len(cue_lines) + 1}\n"
                                         f"{srt_time(offset + cue['at_s'])} --> "
                                         f"{srt_time(offset + cue['end_s'])}\n{name}: {text}\n")
                    offset += shot["duration_s"]
        if sound.stat().st_size != offset * 48000 * 4:
            raise ValueError("Số mẫu âm thanh không khớp timeline")
        playlist.write_text("\n".join(concat_lines) + "\n")
        command("ffmpeg", "-nostdin", "-v", "error", "-f", "concat", "-safe", "1",
                "-i", str(playlist), "-map", "0:v:0", "-c:v", "copy", str(picture))
        pcm_input = ["-f", "s16le", "-ar", "48000", "-ac", "2", "-i", str(sound)]
        loudness = measure_loudness(*pcm_input)
        audible = math.isfinite(float(loudness["input_i"]))
        audio = ["-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]
        if audible:
            stats = ":".join(f"{new}={loudness[old]}" for new, old in (
                ("measured_I", "input_i"), ("measured_TP", "input_tp"),
                ("measured_LRA", "input_lra"), ("measured_thresh", "input_thresh"),
                ("offset", "target_offset")))
            audio += ["-af", f"loudnorm=I=-14:TP=-1.8:LRA=11:linear=true:{stats}"]
        srt = work / "master.srt"
        srt.write_text("\n".join(cue_lines), encoding="utf-8")
        subtitle_input = ["-i", str(srt)] if cue_lines else []
        subtitle_map = ["-map", "2:s:0", "-c:s", "mov_text"] if cue_lines else []
        candidate = work / "master.mp4"
        command("ffmpeg", "-nostdin", "-v", "error", "-i", str(picture), *pcm_input, *subtitle_input,
                "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1", "-c:v", "copy",
                *audio, *subtitle_map, "-t", str(offset), "-movflags", "+faststart", str(candidate))
        checks = check_shape(candidate, offset, settings, subtitles=bool(cue_lines))
        command("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2", "-i",
                str(candidate), "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-")
        checks["full_decode"] = True
        final = measure_loudness("-i", str(candidate))
        integrated, peak = float(final["input_i"]), float(final["input_tp"])
        if audible or cue_lines:
            if not -15 <= integrated <= -13 or peak > -1.5:
                raise ValueError(f"QA âm lượng {destination.name}: {integrated} LUFS, {peak} dBTP")
            checks["loudness"] = True
        srt.replace(destination.with_suffix(".srt"))
        candidate.replace(destination)
        return {"file": str(destination), "sha256": hash_file(destination), "duration_s": offset,
                "subtitle_cues": len(cue_lines), "frames": offset * settings["fps"],
                "lufs": integrated if math.isfinite(integrated) else None,
                "true_peak_dbtp": peak if math.isfinite(peak) else None, "checks": checks}


def render(args, plan):
    from PIL import __version__ as pillow_version

    start = perf_counter()
    destination = args.output_dir.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    cache_dir = args.cache_dir.resolve() if args.cache_dir else destination / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    project_dir = args.project.resolve().parent
    if args.backend == "comfy" and not args.comfy_config:
        raise ValueError("Backend comfy cần --comfy-config")
    if args.backend != "comfy" and args.comfy_config:
        raise ValueError("--comfy-config chỉ dùng với backend comfy")
    config = None
    if args.backend == "comfy":
        from . import comfy

        config = comfy.prepare(args.comfy_config, project_dir)
    settings = {"width": args.width, "height": args.height, "fps": args.fps,
                "threads": 1, "style": plan["visual_style"], "genre": plan["genre"],
                "language": plan["language"], "backend": args.backend}
    if settings["width"] % 2 or settings["height"] % 2:
        raise ValueError("Chiều rộng và chiều cao phải là số chẵn")
    work = [(episode, shot) for episode in plan["episodes"] for shot in episode["shots"]]
    for _, shot in work:
        if "external_clip" in shot:
            approved_clip(project_dir, shot["external_clip"])
        elif args.backend == "clip" or plan["visual_style"] != "2d":
            raise ValueError(f"{shot['id']} cần external_clip đã duyệt cho backend hoặc style đã chọn")
        elif shot["dialogue"] and plan["language"] != "en":
            raise ValueError(f"{shot['id']} cần audio từ Voice Director trong MP4 cục bộ cho thoại ngoài tiếng Anh")
    modules = [Path(__file__), Path(__file__).with_name("cpu.py"), Path(__file__).with_name("plan.py")]
    if config:
        modules.append(Path(__file__).with_name("comfy.py"))
    fingerprints = {path.name: hash_file(path) for path in modules}
    fingerprints.update({"ffmpeg": command("ffmpeg", "-version").stdout.splitlines()[0],
                         "pillow": pillow_version})
    with file_lock(destination / ".render.lock", exclusive_run=True):
        write_json(destination / "plan.json", plan)
        qa_path = destination / "qa.json"
        qa_path.unlink(missing_ok=True)
        checkpoint = {"plan_sha256": hash_data(plan), "settings": settings,
                      "status": "rendering", "shots": {}}
        checkpoint_path = destination / "checkpoint.json"
        write_json(checkpoint_path, checkpoint)
        results = {}
        try:
            with ProcessPoolExecutor(max_workers=args.jobs, mp_context=get_context("spawn")) as pool:
                pending = [pool.submit(render_cached, episode, shot, plan["library"], settings,
                                       fingerprints, cache_dir, project_dir, config)
                           for episode, shot in work]
                for future in as_completed(pending):
                    result = future.result()
                    results[result["shot"]] = result
                    checkpoint["shots"][result["shot"]] = {
                        key: value for key, value in result.items() if key != "file"}
                    write_json(checkpoint_path, checkpoint)
            episodes = [
                make_master([episode], results,
                            destination / "episodes" / episode["id"] / "master.mp4",
                            settings, plan["library"])
                for episode in plan["episodes"]
            ]
            master = (make_master(plan["episodes"], results, destination / "master.mp4", settings,
                                  plan["library"]) if len(episodes) > 1 else episodes[0])
        except Exception as error:
            checkpoint["status"] = "failed"
            checkpoint["error"] = str(error)
            write_json(checkpoint_path, checkpoint)
            raise
        used = resource.getrusage(resource.RUSAGE_SELF)
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        qa = {"status": "PASS", "scope": "technical", "purpose": plan["purpose"],
              "settings": settings, "jobs": args.jobs, "wall_s": round(perf_counter() - start, 3),
              "cpu_user_s": round(used.ru_utime + children.ru_utime, 3),
              "cpu_system_s": round(used.ru_stime + children.ru_stime, 3),
              "process_peak_rss_kib": used.ru_maxrss, "largest_child_peak_rss_kib": children.ru_maxrss,
              "shot_count": len(work), "cache_hits": sum(row["cache_hit"] for row in results.values()),
              "ffmpeg": fingerprints["ffmpeg"], "pillow": pillow_version,
              "episodes": episodes, "master": master, "api_usd": 0, "api_vnd": 0}
        write_json(qa_path, qa)
        checkpoint["status"] = "complete"
        write_json(checkpoint_path, checkpoint)
    return qa


def minimum(maximum):
    def bounded(value):
        number = int(value)
        if not 1 <= number <= maximum:
            raise argparse.ArgumentTypeError(f"chọn số nguyên từ 1 đến {maximum}")
        return number
    return bounded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    planner = subparsers.add_parser("plan")
    renderer = subparsers.add_parser("render")
    for action in (planner, renderer):
        action.add_argument("project", type=Path)
        action.add_argument("--purpose", choices=("smoke", "pilot", "production"),
                            default="production")
    planner.add_argument("--output", type=Path)
    renderer.add_argument("--output-dir", type=Path, required=True)
    renderer.add_argument("--cache-dir", type=Path)
    renderer.add_argument("--backend", choices=("cpu", "comfy", "clip"), default="cpu")
    renderer.add_argument("--comfy-config", type=Path)
    renderer.add_argument("--jobs", type=minimum(16), default=1)
    renderer.add_argument("--width", type=minimum(3840), default=768)
    renderer.add_argument("--height", type=minimum(2160), default=432)
    renderer.add_argument("--fps", type=minimum(60), default=12)
    args = parser.parse_args()
    try:
        plan = build_plan(args.project.resolve(), purpose=args.purpose)
        if args.command == "render":
            print(json.dumps(render(args, plan), indent=2, ensure_ascii=False))
        elif args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            write_json(args.output, plan)
        else:
            print(json.dumps(plan, indent=2, ensure_ascii=False))
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, f"Lỗi: {error}\n")


if __name__ == "__main__":
    main()
