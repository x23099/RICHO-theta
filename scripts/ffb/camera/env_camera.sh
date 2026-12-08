#!/usr/bin/env bash
# Source this file: source ~/theta_ws/env_camera.sh
source /opt/ros/humble/setup.bash
if [ -f "$HOME/ffb/install/setup.bash" ]; then
  source "$HOME/ffb/install/setup.bash"
else
  echo "[env_camera] missing $HOME/ffb/install/setup.bash" >&2
  return 1
fi
export PY="$HOME/theta_ws/theta-env/bin/python3"
export RUN_PY="$PY"
export CFG="$HOME/theta_ws/recordings/2026-11-24/ffb_policy_r01/configs/bird_eye_config_B.json"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-88}"
echo "[env_camera] RUN_PY=$RUN_PY"
echo "[env_camera] CFG=$CFG"
"$RUN_PY" -c "import PySide6, cv2, numpy, rclpy, oit_interfaces.msg; print('[env_camera] env ok')" || echo "[env_camera] env check FAILED"
