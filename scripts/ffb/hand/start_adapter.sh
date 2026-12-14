#!/usr/bin/env bash
set -e
source "$HOME/yopi_ws/env_ffb.sh"
MAG="${MAG:-0.25}"
DURATION="${DURATION:-5000}"
BENCH="${BENCH:-true}"
AUTOCENTER="${AUTOCENTER:-15}"
SIGN="${SIGN:-1.0}"
SOURCE="${SOURCE:-bird_eye}"

ffset "$G923_EVENT" -g 100 -a "$AUTOCENTER"

exec ros2 run oit collision_ffb_node --ros-args \
  -p output_mode:=hardware \
  -p freshness_mode:=challenge \
  -p hardware_armed:=true \
  -p challenge_hardware_armed:=true \
  -p hardware_initial_test_passed:=true \
  -p direction_enabled:=true \
  -p constant_direction_sign:="$SIGN" \
  -p autocenter:="$AUTOCENTER" \
  -p bench_mode:="$BENCH" \
  -p bench_max_magnitude:=0.25 \
  -p max_magnitude:="$MAG" \
  -p challenge_max_age_sec:=0.1 \
  -p challenge_rate_hz:=50.0 \
  -p watchdog_timeout_sec:=0.1 \
  -p expected_source:="$SOURCE" \
  -p device_path:="$G923_EVENT" \
  -p effect_duration_ms:="$DURATION"
