"""Compile authored chapter beats into a deterministic, local film storyboard."""

import json
import math
import re
from pathlib import Path


GENRES = ("horror", "romance", "period", "drama")
VISUAL_STYLES = ("2d", "3d", "live-action")
PURPOSES = ("smoke", "pilot", "production")


class PlanError(ValueError):
    """An input manifest or a continuity decision is invalid."""


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PlanError(f"Duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_constant(value):
    raise PlanError(f"Nonfinite JSON number {value}")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        _reject_constant(value)
    return number


def _read_json(path):
    try:
        value = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_keys,
            parse_constant=_reject_constant,
            parse_float=_finite_float,
        )
    except (OSError, ValueError) as exc:
        raise PlanError(f"{path.name}: {exc}") from exc
    return _object(value, path.name)


def _object(value, label):
    if not isinstance(value, dict):
        raise PlanError(f"{label} must be an object")
    return value


def _array(value, label, *, allow_empty=False):
    if not isinstance(value, list) or (not allow_empty and not value):
        raise PlanError(f"{label} must be {'an' if allow_empty else 'a nonempty'} array")
    return value


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise PlanError(f"{label} must be nonempty text")
    return value


def _id(value, label):
    if not isinstance(value, str) or len(value) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise PlanError(f"{label} must be a lower-case ASCII slug of up to 64 characters")
    return value


def _ref(value, choices, label):
    value = _id(value, label)
    if value not in choices:
        raise PlanError(f"{label} refers to unknown ID {value!r}")
    return value


def _distinct_id(value, seen, label):
    value = _id(value, label)
    if value in seen:
        raise PlanError(f"{label} reuses ID {value!r}")
    seen.add(value)
    return value


def resolve_project_file(root, value):
    """Resolve an existing manifest-relative file, including symlink containment."""
    value = _text(value, "asset path")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value or ":" in value:
        raise PlanError("Asset path must be relative to the project directory")
    try:
        root = Path(root).resolve()
        path = (root / path).resolve()
    except (OSError, RuntimeError) as exc:
        raise PlanError(f"Cannot resolve project file {value!r}") from exc
    if not path.is_relative_to(root) or not path.is_file():
        raise PlanError(f"Project file {value!r} is missing or outside the project directory")
    return path


def _check_rights(value, label):
    rights = _object(value, label)
    _text(rights.get("source"), f"{label}.source")
    _text(rights.get("license"), f"{label}.license")
    if rights.get("commercial_use") is not True:
        raise PlanError(f"{label}.commercial_use must explicitly be true")


def _library(project, directory):
    value = project.get("library")
    if isinstance(value, str):
        library = _read_json(resolve_project_file(directory, value))
    else:
        library = _object(value, "library")
    for group in ("characters", "locations", "motions"):
        entries = _object(library.get(group), f"library.{group}")
        if not entries and group != "characters":
            raise PlanError(f"library.{group} must provide at least one entry")
        for key, value in entries.items():
            label = f"library.{group}.{_id(key, group)}"
            entry = _object(value, label)
            if group == "characters":
                _text(entry.get("name"), f"{label}.name")
                _text(entry.get("face"), f"{label}.face")
                _text(entry.get("voice"), f"{label}.voice")
                wardrobes = _object(entry.get("wardrobes"), f"{label}.wardrobes")
                _ref(entry.get("default_wardrobe"), wardrobes, f"{label}.default_wardrobe")
                for code, wardrobe in wardrobes.items():
                    wardrobe_label = f"{label}.wardrobes.{_id(code, 'wardrobe')}"
                    wardrobe = _object(wardrobe, wardrobe_label)
                    _text(wardrobe.get("description"), f"{wardrobe_label}.description")
            else:
                _text(entry.get("description"), f"{label}.description")
                if group == "locations":
                    _text(entry.get("name"), f"{label}.name")
            if "rights" in entry:
                _check_rights(entry["rights"], f"{label}.rights")
    return library


def _check_dialogue(value, duration, characters, label):
    dialogue = _array(value, label, allow_empty=True)
    previous_start = -1
    previous_end = 0
    for index, value in enumerate(dialogue, start=1):
        line_label = f"{label}[{index}]"
        line = _object(value, line_label)
        _ref(line.get("who"), characters, f"{line_label}.who")
        _text(line.get("text"), f"{line_label}.text")
        if "emotion" in line:
            _text(line["emotion"], f"{line_label}.emotion")
        start = line.get("at_s")
        if type(start) not in (int, float) or not 0 <= start < duration:
            raise PlanError(f"{line_label}.at_s must be within its shot")
        if start <= previous_start or start < previous_end:
            raise PlanError(f"{line_label} starts out of order or overlaps planned dialogue")
        length = line.get("duration_s", 0)
        if "duration_s" in line and (type(length) not in (int, float) or not 0 < length <= duration - start):
            raise PlanError(f"{line_label}.duration_s must fit within its shot")
        previous_start = start
        previous_end = start + length


def _check_facts(facts, label):
    facts = _object(facts, label)
    for key, value in facts.items():
        _id(key, label)
        _text(value, f"{label}.{key}")
    return facts


def _continuity(beat, cast, library, facts, wardrobes, label):
    required = _check_facts(beat.get("continuity_requires", {}), f"{label}.continuity_requires")
    updates = _check_facts(beat.get("continuity_updates", {}), f"{label}.continuity_updates")
    for key, value in required.items():
        if facts.get(key) != value:
            raise PlanError(f"{label} requires {key!r} = {value!r}, found {facts.get(key)!r}")
    for key in updates:
        _ref(key, facts, f"{label}.continuity_updates")
    facts.update(updates)

    changes = _object(beat.get("wardrobe_changes", {}), f"{label}.wardrobe_changes")
    for character, value in changes.items():
        _ref(character, cast, f"{label}.wardrobe_changes")
        change_label = f"{label}.wardrobe_changes.{character}"
        change = _object(value, change_label)
        _text(change.get("reason"), f"{change_label}.reason")
        wardrobes[character] = _ref(
            change.get("wardrobe"),
            library["characters"][character]["wardrobes"],
            f"{change_label}.wardrobe",
        )


def _snapshot(facts, wardrobes):
    return {"facts": facts.copy(), "wardrobes": wardrobes.copy()}


def _shot(beat, offset, chapter_id, library, facts, wardrobes, seen, directory):
    beat = _object(beat, "beat")
    shot_id = _distinct_id(beat.get("id"), seen, "beat.id")
    label = f"beat {shot_id}"
    duration = beat.get("duration_s")
    if type(duration) is not int or not 1 <= duration <= 3600:
        raise PlanError(f"{label}.duration_s must be a whole number from 1 to 3600")
    _ref(beat.get("location"), library["locations"], f"{label}.location")
    _ref(beat.get("motion"), library["motions"], f"{label}.motion")
    cast = _array(beat.get("cast"), f"{label}.cast", allow_empty=True)
    visible = set()
    for character in cast:
        _ref(character, library["characters"], f"{label}.cast")
        _distinct_id(character, visible, f"{label}.cast")
    for key in ("action", "camera", "lighting"):
        _text(beat.get(key), f"{label}.{key}")

    dialogue = beat.get("dialogue", [])
    _check_dialogue(dialogue, duration, library["characters"], f"{label}.dialogue")
    if "external_clip" in beat:
        clip = beat["external_clip"]
        _check_rights(clip, f"{label}.external_clip")
        digest = clip.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise PlanError(f"{label}.external_clip.sha256 must be 64 lower-case hexadecimal characters")
        resolve_project_file(directory, clip.get("path"))
    _continuity(beat, cast, library, facts, wardrobes, label)
    return {
        **beat,
        "chapter_id": chapter_id,
        "start_s": offset,
        "end_s": offset + duration,
        "dialogue": dialogue,
        "wardrobes": {character: wardrobes[character] for character in cast},
    }


def _episodes(project, library, directory):
    episode_ids = set()
    shot_ids = set()
    facts = _check_facts(project.get("initial_state", {}), "initial_state").copy()
    wardrobes = {key: profile["default_wardrobe"] for key, profile in library["characters"].items()}
    episodes = []
    for value in _array(project.get("episodes"), "episodes"):
        episode = _object(value, "episode")
        episode_id = _distinct_id(episode.get("id"), episode_ids, "episode.id")
        _text(episode.get("title"), f"episode {episode_id}.title")
        start = _snapshot(facts, wardrobes)
        chapters = []
        chapter_ids = set()
        shots = []
        offset = 0
        for value in _array(episode.get("chapters"), f"episode {episode_id}.chapters"):
            chapter = _object(value, "chapter")
            chapter_id = _distinct_id(chapter.get("id"), chapter_ids, f"episode {episode_id}.chapter.id")
            _text(chapter.get("title"), f"chapter {chapter_id}.title")
            if "synopsis" in chapter:
                _text(chapter["synopsis"], f"chapter {chapter_id}.synopsis")
            chapter_shots = []
            for beat in _array(chapter.get("beats"), f"chapter {chapter_id}.beats"):
                shot = _shot(beat, offset, chapter_id, library, facts, wardrobes, shot_ids, directory)
                offset = shot["end_s"]
                shots.append(shot)
                chapter_shots.append(shot["id"])
            chapters.append({**{key: value for key, value in chapter.items() if key != "beats"}, "shot_ids": chapter_shots})
        episodes.append({
            **episode,
            "chapters": chapters,
            "duration_s": offset,
            "shots": shots,
            "continuity_in": start,
            "continuity_out": _snapshot(facts, wardrobes),
        })
    return episodes


def _smoke(episodes, library):
    elapsed = 0
    sample = []
    for episode in episodes:
        shots = []
        facts = episode["continuity_in"]["facts"].copy()
        wardrobes = episode["continuity_in"]["wardrobes"].copy()
        for shot in episode["shots"]:
            if elapsed + shot["duration_s"] > 60:
                break
            elapsed += shot["duration_s"]
            shots.append(shot)
            _continuity(shot, shot["cast"], library, facts, wardrobes, f"beat {shot['id']}")
        if shots:
            included = {shot["id"] for shot in shots}
            chapters = []
            for chapter in episode["chapters"]:
                shot_ids = [key for key in chapter["shot_ids"] if key in included]
                if shot_ids:
                    chapters.append({**chapter, "shot_ids": shot_ids})
            sample.append({
                **episode,
                "chapters": chapters,
                "shots": shots,
                "duration_s": shots[-1]["end_s"],
                "continuity_out": _snapshot(facts, wardrobes),
            })
        if len(shots) < len(episode["shots"]):
            break
    if elapsed < 30:
        raise PlanError("Smoke requires a complete leading shot sequence lasting 30–60 seconds")
    return sample


def build_plan(project_path, purpose="pilot"):
    """Return a validated storyboard; all shot times are relative to their episode."""
    if purpose not in PURPOSES:
        raise PlanError(f"Unknown plan purpose {purpose!r}")
    path = Path(project_path).resolve()
    project = _read_json(path)
    if type(project.get("schema_version")) is not int or project["schema_version"] != 1:
        raise PlanError("schema_version must be 1")
    _id(project.get("id"), "project.id")
    _text(project.get("title"), "project.title")
    _text(project.get("language"), "project.language")
    if project.get("genre") not in GENRES:
        raise PlanError(f"genre must be one of {', '.join(GENRES)}")
    if project.get("visual_style") not in VISUAL_STYLES:
        raise PlanError(f"visual_style must be one of {', '.join(VISUAL_STYLES)}")
    if "rights" in project:
        _check_rights(project["rights"], "rights")

    library = _library(project, path.parent)
    episodes = _episodes(project, library, path.parent)
    if purpose == "smoke":
        episodes = _smoke(episodes, library)
    if purpose == "pilot" and not 180 <= sum(episode["duration_s"] for episode in episodes) <= 300:
        raise PlanError("Pilot must run 180–300 seconds in total")
    if purpose == "production":
        for episode in episodes:
            if not 600 <= episode["duration_s"] <= 3600:
                raise PlanError(f"Episode {episode['id']} must run 600–3600 seconds")
    return {**project, "library": library, "episodes": episodes, "purpose": purpose}
