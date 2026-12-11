"""Generate a repeated-scene 8-minute technical test, using both original orbit shots."""
import json
from pathlib import Path
import sys

run = Path(__file__).resolve().parents[1]
visuals = sys.argv[1:] or ["blender-orbits.mp4", "lemo-orbital.mp4"]
cues = {lang: json.loads((run / f"audio/cues-{lang}.json").read_text(encoding="utf-8"))
        for lang in ("vi", "en")}
scenes = [{
    "id": f"S{index + 1:02}",
    "duration_s": 30,
    "video": "video/" + visuals[index % len(visuals)],
    "voice": {lang: f"audio/voice-{lang}.wav" for lang in cues},
    "cues": cues,
} for index in range(16)]
(run / "episode-test.json").write_text(
    json.dumps({"video": [640, 360, 12], "scenes": scenes}, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
