#!/usr/bin/env bash
set -e
source "$HOME/yopi_ws/env_ffb.sh"
OUT="${1:-$HOME/ffb_status_$(date +%Y%m%d_%H%M%S).log}"
echo "[status] logging to $OUT"
exec ros2 topic echo /collision/ffb_status > "$OUT"
