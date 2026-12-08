#!/usr/bin/env bash
set -e
source "$HOME/yopi_ws/env_ffb.sh"
LAUNCH="$HOME/yopi_ws/kobuki_launch_no_ffb_follow.py"
if [ ! -f "$LAUNCH" ]; then
  echo "missing $LAUNCH" >&2
  exit 1
fi
exec ros2 launch "$LAUNCH"
