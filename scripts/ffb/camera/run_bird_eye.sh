#!/usr/bin/env bash
set -e
cd "$HOME/theta_ws"
source "$HOME/theta_ws/env_camera.sh"
ROOT="${ROOT:-recordings/2026-12-08/field_safety_r01}"
LABEL="${LABEL:-ffb_B_field_safety_r01}"
exec "$RUN_PY" src/run_field_experiment.py \
  --config "$CFG" \
  --record-dir "$ROOT/bird_eye_B" \
  --experiment-label "$LABEL" \
  --camera-device "${CAM:-0}" \
  --odom-topic "${ODOM:-/odom}" \
  --allow-dirty-git --skip-tests
