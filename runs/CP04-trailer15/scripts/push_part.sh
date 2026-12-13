#!/usr/bin/env bash
# Đẩy một thư mục kết quả lên nhánh tạm work/<run_id>/<tên> (thay artifact khi storage đầy).
set -euo pipefail
DIR=$1; NAME=$2; BR="work/${GITHUB_RUN_ID}/${NAME}"
cd "$DIR"
git init -q && git checkout -q -b "$BR"
git config user.name "github-actions[bot]" && git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -A && git commit -qm "part $NAME run $GITHUB_RUN_ID"
for i in 1 2 3 4; do git push -q "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "HEAD:refs/heads/$BR" && exit 0; sleep $((i*5)); done
exit 1
