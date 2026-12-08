#!/usr/bin/env bash
# Source this file: source ~/yopi_ws/env_ffb.sh
source /opt/ros/humble/setup.bash
if [ -f "$HOME/yopi_ws/install/setup.bash" ]; then
  source "$HOME/yopi_ws/install/setup.bash"
else
  echo "[env_ffb] missing $HOME/yopi_ws/install/setup.bash (build first)" >&2
  return 1
fi
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-88}"

_g923=""
for candidate in /dev/input/by-id/*G923*event-joystick; do
  [ -e "$candidate" ] && { _g923="$candidate"; break; }
done
if [ -z "$_g923" ]; then
  _name=$(ls /dev/input/by-id/ 2>/dev/null | grep -i G923 | grep event-joystick | head -1)
  [ -n "$_name" ] && _g923="/dev/input/by-id/$_name"
fi
if [ -z "$_g923" ] || [ ! -e "$_g923" ]; then
  echo "[env_ffb] G923 event not found. Current by-id devices:" >&2
  ls -l /dev/input/by-id/ 2>/dev/null | grep -i G923 >&2 || true
  return 1
fi
export G923_EVENT="$_g923"

echo "[env_ffb] ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "[env_ffb] G923_EVENT=$G923_EVENT"
echo "[env_ffb] oit=$(ros2 pkg prefix oit 2>/dev/null || echo NOT_FOUND)"
echo "[env_ffb] twist_mux=$(ros2 pkg prefix twist_mux 2>/dev/null || echo NOT_FOUND)"
