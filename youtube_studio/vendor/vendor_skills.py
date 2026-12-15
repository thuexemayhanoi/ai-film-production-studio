#!/usr/bin/env python3
"""Cài lại các Agent Skill YouTube đã duyệt vào .claude/skills theo allowlist, ghim SHA.

    python3 youtube_studio/vendor/vendor_skills.py --src /tmp/yt-src      # clone (nếu thiếu) + copy
    python3 youtube_studio/vendor/vendor_skills.py --verify               # chỉ so hash với manifest

Chỉ chép tệp trong allowlist; không chạy installer của repo gốc; không ghi vào HOME.
Mỗi skill giữ LICENSE gốc; bản vá chính sách dự án ghi trong VENDOR_MANIFEST.json.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = ROOT / ".claude" / "skills"
MANIFEST = Path(__file__).with_name("VENDOR_MANIFEST.json")

POLICY_HEADER = """> **CHÍNH SÁCH DỰ ÁN (ai-film-production-studio, CP07) — ưu tiên hơn nội dung bên dưới**
> - Đăng/sửa video chỉ qua `python3 -m youtube_studio publish` (channel guard: một token OAuth cho mỗi kênh,
>   kiểm `whoami` khớp `channel_id` trong `channels/<kênh>.json` trước mọi lệnh ghi).
> - Mặc định dry-run. Không `--confirm` lên kênh thật khi chủ kênh chưa duyệt từng video.
> - Không dịch vụ trả phí/bên thứ ba (WoopSocial, Groq, OpenAI, DataForSEO…), không yt-dlp tải video người khác.
> - Không tạo view, like, sub, bình luận giả. Token và API key nằm ngoài repo (`~/.youtube-studio/`).

"""

SOURCES = [
    {
        "name": "ultimate-youtube",
        "repo": "ksriramreddy/ultimate-youtube-skill",
        "sha": "e5f1bf87209c28a5cc1710a21adc91c772f28dc2",
        "license": "MIT",
        "src": "skills/ultimate-youtube",
        "extra_root_files": ["LICENSE", "NOTICE.md"],
        "include": ["SKILL.md", "requirements.txt", "scripts/*.py", "scripts/ytkit/*.py",
                    "workflows/*.md", "references/*.md", "templates/*.md"],
        "exclude": [],
        "role": "Data API/Analytics/Reporting: upload dry-run→confirm, quota, analytics, đối thủ, SEO lint",
        "patch_skill_md": True,
    },
    {
        "name": "youtube-skill",
        "repo": "social-media-skills/youtube-skill",
        "sha": "0ea92bf1ecd0096ac1bcfcb8afad5a0d25aa7748",
        "license": "MIT (fonts OFL-1.1, YuNet MIT)",
        "src": "skills/youtube-skill",
        "extra_root_files": ["LICENSE"],
        "include": ["SKILL.md", "scripts/*.py", "references/youtube-seo.md", "fonts/*",
                    "models/*", "evals/evals.json"],
        "exclude": ["scripts/upload_parts.py"],
        "role": "Kiểm gói upload theo giới hạn YouTube, chọn khung + render thumbnail, phụ đề sạch",
        "patch_skill_md": True,
        # Poppins thiếu 31 ký tự tiếng Việt (Ắ, Ơ, Ư, Ế, ộ…): cho phép đổi font chữ thumbnail qua biến môi trường.
        "code_patches": [{
            "file": "scripts/thumbnail.py",
            "old": 'f = font("Poppins-ExtraBold.ttf", size)',
            "new": 'f = font(os.environ.get("YT_THUMB_FONT", "Poppins-ExtraBold.ttf"), size, os.environ.get("YT_THUMB_FONT_WEIGHT"))',
            "why": "Hỗ trợ chữ tiếng Việt trên thumbnail (Inter.ttf OFL có đủ dấu)",
        }],
    },
]
for _sk in ["yt-script", "yt-package", "yt-retention", "yt-shorts", "yt-chapters", "yt-edit"]:
    SOURCES.append({
        "name": _sk,
        "repo": "utillayer/youtube-agent-skill",
        "sha": "e0ac1e7476e71bed780a6e2ae19a929e40146c87",
        "license": "MIT",
        "src": f"skills/{_sk}",
        "extra_root_files": ["LICENSE"],
        "include": ["SKILL.md", "*.py", "*.json"],
        "exclude": [],
        "role": "Công cụ đo không phụ thuộc: hook, title+thumb, retention, Shorts, chapters, dead air",
        "patch_skill_md": False,
    })

NOT_INSTALLED = [
    {"repo": "AgriciDaniel/claude-youtube", "sha": "6b4b9d94c3b2c0f07058610a7d241fb2cea53c1e",
     "license": "MIT", "verdict": "PASS · tham khảo, không cài",
     "why": "Trùng ultimate-youtube (NOTICE của ultimate ghi đã hợp nhất ý tưởng repo này); installer curl|bash vào HOME"},
    {"repo": "AgriciDaniel/youtube-scout", "sha": "8edb2b66cb2da969d54ece257d0a81047f5f8c8e",
     "license": "MIT", "verdict": "PASS · tham khảo, không cài",
     "why": "Trùng yt_competitors/yt_trends; replay hotspot dựa yt-dlp (rủi ro Điều khoản YouTube); test 62/62 PASS"},
    {"repo": "adityaarsharma/youtube-marketing-skills", "sha": "ccf3985b05f5a5b48c1c593658501bce88ed4aa4",
     "license": "MIT", "verdict": "PASS · tham khảo, không cài",
     "why": "Trùng analytics/ghi SEO; server Express cổng 3000, tokens.json lưu cạnh mã nguồn (dễ lộ khi commit), installer curl|bash"},
    {"repo": "mateogasme/youtube-studio-mcp", "sha": "e464ef58ea8b721dacf2ad0d719ab3b2e2065994",
     "license": "MIT", "verdict": "PASS · tham khảo, không cài",
     "why": "Trùng chức năng ultimate (32 tool, có xoá video/bình luận); cần npm build + OAuth; để dành nếu cần MCP cho Claude Desktop"},
    {"repo": "utillayer/youtube-agent-skill (yt-seo, yt-audit, yt-plan, yt-comment, yt-research, yt-viral)",
     "sha": "e0ac1e7476e71bed780a6e2ae19a929e40146c87", "license": "MIT", "verdict": "Không cài phần này",
     "why": "Quy trình Markdown trùng workflows của ultimate-youtube"},
]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ensure_clone(src_root: Path, repo: str, sha: str) -> Path:
    d = src_root / repo.replace("/", "__")
    if not (d / ".git").exists():
        subprocess.run(["git", "clone", "-q", f"https://github.com/{repo}", str(d)], check=True)
    subprocess.run(["git", "-C", str(d), "fetch", "-q", "--depth", "1", "origin", sha], check=False)
    subprocess.run(["git", "-C", str(d), "checkout", "-q", sha], check=True)
    return d


def wanted(rel: str, inc: list[str], exc: list[str]) -> bool:
    return any(fnmatch.fnmatch(rel, p) for p in inc) and not any(fnmatch.fnmatch(rel, p) for p in exc)


def install(src_root: Path) -> dict:
    files = {}
    for s in SOURCES:
        repo_dir = ensure_clone(src_root, s["repo"], s["sha"])
        base = repo_dir / s["src"]
        dest = SKILLS_DIR / s["name"]
        if dest.exists():
            shutil.rmtree(dest)
        for f in sorted(base.rglob("*")):
            if not f.is_file() or "__pycache__" in f.parts:
                continue
            rel = f.relative_to(base).as_posix()
            if wanted(rel, s["include"], s["exclude"]):
                (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest / rel)
        for extra in s["extra_root_files"]:
            shutil.copy2(repo_dir / extra, dest / f"UPSTREAM_{extra}")
        for cp in s.get("code_patches", []):
            target = dest / cp["file"]
            src_text = target.read_text(encoding="utf-8")
            if src_text.count(cp["old"]) != 1:
                raise SystemExit(f"patch không khớp đúng 1 chỗ: {target}")
            target.write_text(src_text.replace(cp["old"], cp["new"]), encoding="utf-8")
        if s["patch_skill_md"]:
            md = dest / "SKILL.md"
            text = md.read_text(encoding="utf-8")
            end = text.find("\n---", 3)  # sau frontmatter
            if end > 0 and POLICY_HEADER not in text:
                cut = end + 4
                md.write_text(text[:cut] + "\n\n" + POLICY_HEADER + text[cut:].lstrip("\n"), encoding="utf-8")
        for f in sorted(dest.rglob("*")):
            if f.is_file():
                files[f.relative_to(ROOT).as_posix()] = sha256(f)
    manifest = {
        "schema": "cp07-vendor/1",
        "installed": [{k: v for k, v in s.items() if k not in ("include", "exclude")} |
                      {"include": s["include"], "exclude": s["exclude"]} for s in SOURCES],
        "not_installed": NOT_INSTALLED,
        "files": files,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify() -> int:
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    bad = [p for p, h in m["files"].items() if not (ROOT / p).exists() or sha256(ROOT / p) != h]
    print(json.dumps({"files": len(m["files"]), "mismatch": bad}, ensure_ascii=False))
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, help="thư mục clone nguồn (ngoài repo)")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    if a.verify:
        return verify()
    if not a.src:
        ap.error("--src hoặc --verify")
    if ROOT in a.src.resolve().parents:
        ap.error("--src phải nằm ngoài repo")
    m = install(a.src.resolve())
    print(f"installed {len(m['installed'])} skills, {len(m['files'])} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
