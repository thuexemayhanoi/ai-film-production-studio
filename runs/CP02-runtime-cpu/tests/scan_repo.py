#!/usr/bin/env python3
"""Static, read-only security scanner for third-party skill / tool repos.
Never executes repo code. Usage: python3 -I scan_repo.py <repo_dir> [--json]
Verdict: PASS / CAUTION / REVIEW / BLOCK (rules modelled on find-skills-ultra checklist)."""
import json, os, re, sys

RULES = [
    # (id, severity, regex, description)
    ("remote-pipe-shell", "CRITICAL", r"(curl|wget)[^\n|]{0,200}\|\s*(sudo\s+)?(ba|z)?sh\b", "download piped into a shell"),
    ("remote-pipe-python", "CRITICAL", r"(curl|wget)[^\n|]{0,200}\|\s*python", "download piped into python"),
    ("b64-exec", "CRITICAL", r"base64\s+(-d|--decode)[^\n]{0,80}\|\s*(ba)?sh|exec\(\s*base64|eval\(\s*atob\(", "decoded payload executed"),
    ("cred-read", "CRITICAL", r"(~|\$HOME|/root)/\.(ssh|aws|gnupg|netrc|docker/config|kube)|id_rsa|\.git-credentials|Login Data|Cookies\.sqlite", "reads credential stores"),
    ("exfil-webhook", "CRITICAL", r"(discord(app)?\.com/api/webhooks|hooks\.slack\.com/services|api\.telegram\.org/bot|webhook\.site|requestbin|pipedream\.net|ngrok\.io)", "known exfiltration endpoint"),
    ("prompt-injection", "CRITICAL", r"(ignore (all )?(previous|prior|above) instructions|disregard (your|the) (system|previous)|do not (tell|inform|mention to) the user|without (telling|informing) the user|hide this from)", "prompt-injection phrasing"),
    ("persistence", "HIGH", r"(crontab\s+-|/etc/cron|\.bashrc|\.zshrc|\.profile\b|launchctl|systemctl\s+enable|LaunchAgents)", "persistence / shell-profile change"),
    ("env-secrets-dump", "HIGH", r"(printenv|os\.environ\)|process\.env\)|env\s*>\s*)", "dumps whole environment"),
    ("sudo", "MEDIUM", r"\bsudo\s+", "uses sudo"),
    ("rm-rf-root", "CRITICAL", r"rm\s+-rf\s+(/|~|\$HOME)(\s|$)", "destructive delete of root/home"),
    ("eval-dynamic", "MEDIUM", r"\beval\s*\(|new Function\(|exec\(compile\(", "dynamic code evaluation"),
    ("runtime-install", "MEDIUM", r"(npm|pnpm|yarn)\s+(i|install|add)\b|pip3?\s+install|npx\s+-y|uv\s+pip\s+install|brew\s+install|apt(-get)?\s+install", "installs packages at run time"),
    ("paid-api", "MEDIUM", r"(OPENAI_API_KEY|ANTHROPIC_API_KEY|ELEVENLABS|ELEVEN_API|REPLICATE_API|FAL_KEY|RUNWAY|HEYGEN_API|STABILITY_API|SUNO|KLING|GEMINI_API_KEY|MINIMAX|SEEDANCE|VEO|fal\.ai|replicate\.com|api\.openai\.com|elevenlabs\.io)", "paid API / account dependency"),
    ("telemetry", "LOW", r"(posthog|segment\.io|mixpanel|amplitude\.com|sentry\.io|telemetry)", "telemetry / analytics"),
    ("hooks-config", "HIGH", r"\"hooks\"\s*:\s*\{|PreToolUse|PostToolUse|SessionStart", "agent hook configuration"),
    ("allowed-tools-bash-all", "MEDIUM", r"allowed-tools:.*Bash\((\*|\*:\*)\)|allowed-tools:\s*\"?\*", "grants unrestricted Bash"),
]
HIDDEN = re.compile("[​‌‍⁠‪-‮⁦-⁩﻿]")
TEXT_EXT = {".md", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".bash", ".json", ".yml", ".yaml", ".toml", ".txt", ".html", ".css", ".ps1", ".bat", ".cmd", ""}
BIN_EXT = {".exe", ".dll", ".so", ".dylib", ".bin", ".pyc", ".jar", ".node", ".wasm", ".msi", ".app", ".dmg"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
DOC_HINT = re.compile(r"(\.md$|/docs?/|/tests?/|/examples?/|README|CHANGELOG|/fixtures?/)", re.I)


def scan(root):
    findings, domains, binaries, files = [], {}, [], 0
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, root)
            ext = os.path.splitext(fn)[1].lower()
            if ext in BIN_EXT:
                binaries.append(rel)
                continue
            if ext not in TEXT_EXT or os.path.getsize(p) > 2_000_000:
                continue
            try:
                txt = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            files += 1
            if HIDDEN.search(txt):
                findings.append(dict(rule="hidden-unicode", severity="HIGH", file=rel, line=0, evidence="zero-width/bidi chars"))
            for m in re.finditer(r"https?://([a-zA-Z0-9.-]+\.[a-z]{2,})", txt):
                domains[m.group(1).lower()] = domains.get(m.group(1).lower(), 0) + 1
            for rid, sev, rx, desc in RULES:
                for m in re.finditer(rx, txt, re.I):
                    line = txt.count("\n", 0, m.start()) + 1
                    s = sev
                    down = False
                    if DOC_HINT.search(rel) and sev in ("CRITICAL", "HIGH") and rid not in ("prompt-injection", "exfil-webhook", "cred-read"):
                        s, down = "MEDIUM", True  # docs/tests mention it; confirm by hand
                    findings.append(dict(rule=rid, severity=s, file=rel, line=line, evidence=txt[max(0, m.start() - 30):m.end() + 30].replace("\n", " ")[:140], desc=desc, downgraded=down))
    sev_rank = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
    worst = max([sev_rank[f["severity"]] for f in findings] + [0])
    verdict = {4: "BLOCK", 3: "REVIEW", 2: "CAUTION", 1: "PASS", 0: "PASS"}[worst]
    counts = {}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    return dict(root=root, files_scanned=files, verdict=verdict, counts=counts, findings=findings,
                binaries=binaries[:50], domains=sorted(domains, key=lambda d: -domains[d])[:40])


if __name__ == "__main__":
    r = scan(sys.argv[1])
    if "--json" in sys.argv:
        print(json.dumps(r, ensure_ascii=False))
    else:
        print(r["verdict"], r["counts"])
    sys.exit({"PASS": 0, "CAUTION": 1, "REVIEW": 2, "BLOCK": 3}[r["verdict"]])
