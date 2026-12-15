"""Job = một video trên một kênh. Trạng thái và checkpoint nằm trong <job_dir>/state.json."""
from __future__ import annotations

from pathlib import Path

from . import channels
from functools import lru_cache

from .common import ROOT, hash_obj, now_iso, read_json, sha256_file, write_json


@lru_cache(maxsize=1)
def code_version() -> str:
    """Đổi mã agent hoặc skill vendored => mất hiệu lực cache."""
    pkg = Path(__file__).parent
    files = sorted(p for p in pkg.rglob("*.py") if "tests" not in p.parts)
    files.append(pkg / "vendor" / "VENDOR_MANIFEST.json")
    return hash_obj({str(p.relative_to(ROOT)): sha256_file(p) for p in files if p.exists()})

STAGES = ["research", "script", "qa", "thumbnail", "seo", "shorts", "publish",
          "analytics", "growth", "monetization"]


class Job:
    def __init__(self, job_dir: Path):
        self.dir = Path(job_dir).resolve()
        self.spec_path = self.dir / "job.json"
        self.spec = read_json(self.spec_path)
        if not self.spec:
            raise FileNotFoundError(f"Thiếu {self.spec_path}")
        self.channel = channels.load(self.spec["channel"])
        self.state = read_json(self.dir / "state.json", {"job_id": self.id, "stages": {}})

    @property
    def id(self) -> str:
        return self.spec.get("job_id") or self.dir.name

    def path(self, key: str) -> Path | None:
        v = self.spec.get(key)
        if not v:
            return None
        p = Path(v)
        return p if p.is_absolute() else (self.dir / p).resolve()

    def out(self, *parts: str) -> Path:
        p = self.dir.joinpath("out", *parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def input_hash(self, stage: str, extra: dict | None = None) -> str:
        files = {}
        for k in ("video", "script", "transcript", "analytics_csv", "retention_csv", "assets_license"):
            p = self.path(k)
            if p and p.exists():
                files[k] = sha256_file(p)
        return hash_obj({"stage": stage, "code": code_version(), "spec": self.spec, "channel": self.channel, "files": files, **(extra or {})})

    def cached(self, stage: str, h: str) -> dict | None:
        s = self.state["stages"].get(stage)
        if s and s.get("input_hash") == h and s.get("status") in ("PASS", "WARN", "DRY_RUN"):
            res = read_json(self.out(f"{stage}.json"))
            if res is not None:
                return {**res, "cache_hit": True}
        return None

    def save(self, stage: str, result: dict, h: str) -> dict:
        result = {"stage": stage, "job_id": self.id, "channel": self.channel["key"], "at": now_iso(), **result}
        write_json(self.out(f"{stage}.json"), result)
        self.state["stages"][stage] = {"status": result.get("status"), "input_hash": h, "at": result["at"]}
        self.state["updated"] = result["at"]
        write_json(self.dir / "state.json", self.state)
        return result

    def result(self, stage: str) -> dict:
        return read_json(self.out(f"{stage}.json"), {}) or {}
