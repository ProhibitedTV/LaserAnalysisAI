#!/usr/bin/env bash
# Run as an ordinary user from outside the unpacked application.
set -euo pipefail
bundle=$(realpath "$1")
mode=$2
fixture=$(realpath "$3")
export HOME
HOME=$(mktemp -d)
cd "$HOME"
getconf GNU_LIBC_VERSION

if [[ $mode == desktop ]]; then
  export QT_QPA_PLATFORM=xcb
  "$bundle/LaserLab" --smoke-first-run
  "$bundle/LaserLab" --smoke-ocr-controls
  ulimit -c 0
  "$bundle/LaserLab" >startup.log 2>&1 &
  app_pid=$!
  trap 'kill "$app_pid" 2>/dev/null || true; wait "$app_pid" 2>/dev/null || true' EXIT
  for attempt in {1..40}; do
    if xwininfo -root -tree 2>/dev/null | grep -F "LaserLab Community Science"; then
      exit 0
    fi
    if ! kill -0 "$app_pid" 2>/dev/null; then break; fi
    sleep 1
  done
  cat startup.log
  exit 1
fi

[[ $mode == cli ]]
cli="$bundle/LaserLabCLI"
"$cli" build-info
mkdir broken good
printf 'truncated' >broken/bad.png
cp "$fixture" good/test.png
reject_broken() {
  local rc=0
  "$cli" init --source broken --kind image-set --label laser --experiment trial >bad.log 2>&1 || rc=$?
  cat bad.log
  [[ $rc == 2 ]]
  grep -q 'No frames were ingested' bad.log
}
reject_broken
"$cli" init --source good --kind image-set --label laser --experiment trial >/dev/null
find trial -type f -exec sha256sum {} + | sort >before
test -s before
reject_broken
find trial -type f -exec sha256sum {} + | sort >after
[[ $(sha256sum <before) == "$(sha256sum <after)" ]]
"$cli" run --experiment trial --protocol anomaly --blind-seed 1234 >/dev/null
"$cli" report --experiment trial --format both >/dev/null
"$cli" bundle --experiment trial --output sealed.zip
test -s sealed.zip
echo 'Invalid capture, retry, preservation, analysis, report and sealed export passed.'
