#!/usr/bin/env bash
set -euo pipefail

retry() {
    local attempt=1
    until "$@"; do
        if (( attempt >= 3 )); then
            printf 'Lỗi sau %s lần: %s\n' "$attempt" "$*" >&2
            return 1
        fi
        printf 'Thử lại (%s/3): %s\n' "$((attempt + 1))" "$*" >&2
        sleep "$((attempt * 5))"
        (( attempt += 1 ))
    done
}

case "${1:-}" in
    ffmpeg|chromium) ;;
    *) printf 'Cách dùng: %s {ffmpeg|chromium}\n' "$0" >&2; exit 2 ;;
esac

if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
    retry sudo apt-get update -q
    retry sudo apt-get install -y -q ffmpeg
fi

if [[ "$1" == chromium ]]; then
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
    npm init -y >/dev/null
    retry npm i --no-audit --no-fund playwright@1.63.0
    retry npx playwright install-deps chromium
    retry npx playwright install chromium
fi
