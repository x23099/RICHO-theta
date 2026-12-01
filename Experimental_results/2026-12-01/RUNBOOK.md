# 2026-12-01 G923 ゲイン/applied確認 → 0.15再試験 → 0.20

今日の目的は、11/26の「0.15が効かない」を**正しく適用した0.15**で再確認すること。
11/26の起動は`max_magnitude=0.10`だった可能性があり、実効値が0.10だった疑いがある。
**0.20へ上げる前に、ゲイン100とapplied_magnitudeを確定する。**

## 0. 安全条件（今日ずっと）

- ベンチ専用。フィールドの`max_magnitude=0.05`は変えない。
- 0.15/0.20は連続で強い。**車輪を浮かせた状態でstatus確認 → 接地は低速・広い場所・安全確認者・即停止**。
- 異常な振動・発熱・引っかかり・ロックで即中止。
- `collision_ffb_node`と`ffb_follow`は排他（`/tmp/oit-g923-ffb-writer.lock`）。同時に起動しない。
- 操縦者以外の安全確認者を置く。

## 1. ハンコンPC（hsr）: ゲインを明示

### 1.1 writerが1つだけか確認

```bash
pgrep -af 'collision_ffb_node|ffb_follow'
```

両方出たら片方を止める。何も出ない状態から始める。

### 1.2 ゲイン/autocenterを手で確認（重要）

```bash
export G923_EVENT=$(ls /dev/input/by-id/*G923*event-joystick | head -1)
echo "$G923_EVENT"
ffset "$G923_EVENT" -g 100 -a 15
```

- 何もエラーが出なければゲイン100・autocenter15が入った。
- `set gain: Invalid argument` が出たら**G923ドライバがFF_GAIN非対応**。ゲインは原因から外れる（autocenterは入る）。この場合はそのまま次へ。

### 1.3 起動時にゲインも設定するパッチ

`collision_ffb_node.py`はautocenterだけ設定している。起動時もゲイン100を明示する。

```bash
python3 - <<'PY'
import re
from pathlib import Path
p = Path.home()/"yopi_ws/src/oit/oit/collision_ffb_node.py"
s = p.read_text()
if '"-g"' in s:
    raise SystemExit("gain already set")
pat = re.compile(r'\[\s*"ffset"\s*,\s*device_path\s*,\s*"-a"\s*,\s*str\(autocenter\)\s*\]')
if not pat.search(s):
    raise SystemExit("ffset call not found; check the autocenter patch")
p.with_suffix(".py.bak3").write_text(s)
s = pat.sub('["ffset", device_path, "-g", "100", "-a", str(autocenter)]', s, count=1)
s = s.replace('f"Autocenter set to {autocenter}%"',
              'f"FF gain set to 100%, autocenter set to {autocenter}%"', 1)
p.write_text(s)
print("patched", p)
PY
python3 -m py_compile ~/yopi_ws/src/oit/oit/collision_ffb_node.py
cd ~/yopi_ws && colcon build --base-paths src --packages-select oit
source install/setup.bash
```

### 1.4 上限値を確認

```bash
grep -n "BENCH_HARDWARE_MAX_MAGNITUDE" ~/yopi_ws/src/oit/oit/collision_ffb_node.py
```

0.20以上であること（今日は0.20まで）。

### 1.5 起動（まず0.15）

```bash
cd ~/yopi_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=88
export ROS_LOCALHOST_ONLY=0
export G923_EVENT=$(ls /dev/input/by-id/*G923*event-joystick | head -1)

ros2 run oit collision_ffb_node --ros-args \
  -p output_mode:=hardware \
  -p freshness_mode:=challenge \
  -p hardware_armed:=true \
  -p challenge_hardware_armed:=true \
  -p hardware_initial_test_passed:=true \
  -p direction_enabled:=true \
  -p constant_direction_sign:=1.0 \
  -p autocenter:=15 \
  -p bench_mode:=true \
  -p bench_max_magnitude:=0.15 \
  -p max_magnitude:=0.15 \
  -p challenge_max_age_sec:=0.1 \
  -p challenge_rate_hz:=50.0 \
  -p watchdog_timeout_sec:=0.1 \
  -p device_path:="$G923_EVENT" \
  -p effect_duration_ms:=120
```

**`max_magnitude`をテスト値と同じ0.15にする。** 11/26はここが0.10だった。
起動ログに `FF gain set to 100%, autocenter set to 15%` が出ること。

### 1.6 status確認（別ターミナル）

```bash
source /opt/ros/humble/setup.bash
source ~/yopi_ws/install/setup.bash
export ROS_DOMAIN_ID=88
ros2 param get /collision_ffb_node max_magnitude
ros2 param get /collision_ffb_node bench_mode
ros2 topic echo /collision/ffb_status
```

箱を経路に入れてCRITICALにしたとき、次を**記録**する。

```text
output_active: true
requested_magnitude: 0.4
applied_magnitude: 0.15   ← ここが0.10なら max_magnitude の意味を確認
pattern: 1 (steady)
direction: -1             ← 箱が左
fault: false
```

`applied_magnitude`が0.15でなければ、0.15の試験になっていない。**走行で体感を評定しない。**

## 2. カメラPC: B config（continuous）

```bash
cd ~/theta_ws
export PY=~/theta_ws/theta-env/bin/python3
export RUN_PY=<PySide6/cv2/numpyが入っているpython>
export DATE=2026-12-01
export RUN=ffb_gain_applied_r01
export ROOT=recordings/$DATE/$RUN
export BASE=src/bird_eye_config_ttc_v12_ffb_reliability_20260929.json
export CAM=0
export ODOM=/odom

mkdir -p "$ROOT"
cp Experimental_results/2026-12-01/record_2026-12-01.csv "$ROOT/record.csv"

"$PY" Experimental_results/2026-11-24/ffb_policy_comparison_r01/make_condition_configs.py \
  --base "$BASE" --output-dir "$ROOT/configs"

# Bだけcontinuousへ（11/26と同じ）
"$PY" - <<'PY'
import json, os
p = os.path.join(os.environ['ROOT'], 'configs', 'bird_eye_config_B.json')
d = json.load(open(p))
d['collision_ffb_cadence'] = 'continuous'
json.dump(d, open(p, 'w'), indent=2)
print('cadence =', d['collision_ffb_cadence'],
      'policy =', d['collision_ffb_mapping_policy'])
PY

"$PY" Experimental_results/2026-11-24/ffb_policy_comparison_r01/preflight.py \
  --config "$ROOT/configs/bird_eye_config_B.json" --expect side_direction
```

`"ok": true`、`publish_enabled: 1`、`relay_enabled: 1`、`cadence=continuous`を確認。

## 3. 駆動とrunner

**`kobuki_launch.py`は使わない**（`ffb_follow`が起動してwriterロックを奪う）。
11/26で使った`kobuki_launch_no_ffb_follow.py`を使う。

```bash
ros2 launch oit kobuki_launch_no_ffb_follow.py
# 別ターミナル
ros2 topic info /cmd_vel -v   # publisherが1つ
ros2 topic hz /odom
```

```bash
"$RUN_PY" src/run_field_experiment.py \
  --config "$ROOT/configs/bird_eye_config_B.json" \
  --record-dir "$ROOT/bird_eye_B_015" \
  --experiment-label ffb_B_015_gain100_r01 \
  --camera-device "$CAM" --odom-topic "$ODOM"
```

## 4. 試験（1回目: 0.15）

1. **車輪を浮かせたまま**、箱を青い経路に入れ、`ffb_status`の`applied_magnitude=0.15`を確認。
2. 接地。箱は**左0.15〜0.2 m、前方1.2〜1.3 m**、青い経路の帯の中。
3. 0.35〜0.4 m/sで前進。**最初のCRITICALで停止**（真横まで行かない）。
4. 左へ短く操舵 → 危険側が重いか。右へ短く操舵 → 逆側が軽いか。
5. `record.csv`のB run=1へ、applied/pattern/directionと評定を記入。

判定：

| 結果 | 次 |
|---|---|
| 左が重い | **成功。0.20は不要**。0.15を知覚閾値候補として記録 |
| 左右とも同じ | 0.20へ（§5） |
| 左が軽い/右が重い | 符号逆。`constant_direction_sign=-1.0`で再起動して1回だけ再確認 |

## 5. 試験（2回目: 0.20）

adapterを`Ctrl-C`し、`max_magnitude:=0.20`で再起動する（`bench_max_magnitude:=0.20`）。

```bash
ros2 run oit collision_ffb_node --ros-args \
  ... 同じ ... \
  -p bench_max_magnitude:=0.20 \
  -p max_magnitude:=0.20 \
  ...
```

1. 浮かせて`applied_magnitude=0.20`を確認。
2. 0.15と同じ条件・同じ停止位置で1回。
3. `record.csv`のB run=2へ記入。

0.20で感じればそこで終了。**0.25/0.30は今日やらない**（必要なら次回、短いパルスで段階試験）。

## 6. 記録項目（毎回）

- `applied_magnitude`、`pattern`、`direction`、`output_active`
- 箱の左右・横位置・前方距離、速度
- 危険側の重さ（1〜5）、逆側の重さ（1〜5）
- 方向が逆に感じた回数、中止回数
- 気づいた点（振動、音、重さの出方）

## 7. 終了処理

```bash
# adapter停止後
ffset "$G923_EVENT" -a 15
# bench_mode=false / max_magnitude=0.05 の通常起動に戻す
```

archiveはカメラPCの`recordings/2026-12-01/ffb_gain_applied_r01/`と`~/Downloads`に残す。
