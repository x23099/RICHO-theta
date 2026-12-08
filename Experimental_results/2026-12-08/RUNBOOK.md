# 2026-12-08 フィールド安全レビュー（0.25、連続方式、残留力）

12/05で**0.25を採用**し、連続性は`effect_duration_ms=5000` + 4秒再playで解決した。
今日の目的は、**0.25をフィールドで使えるか**を安全面で確認すること。

- ベンチで残留力/Ctrl-C/USB切断を確認する。
- フィールド候補の2000ms + 1.5秒再playを確認する。
- 低速度フィールドで1〜2回だけ試し、操作を妨げないかを見る。

> 0.25は0.05の5倍。いきなり通常走行しない。車輪を浮かせた静的試験 → 低速フィールドの順。

## 0. 安全条件

- フィールドの通常運用は**0.05のまま**。今日はレビュー用に0.25を明示指定する。
- 車輪を浮かせた静的試験から。接地は低速・広い場所・安全確認者・e-stop。
- 異常な振動・発熱・ロック・意図しない操舵で即中止。
- `collision_ffb_node`と`ffb_follow`は排他（`/tmp/oit-g923-ffb-writer.lock`）。
- watchdog 0.1s、単一writer、fail-closedを維持する。

## 1. コード状態の確認（ハンコンPC）

```bash
cd ~/yopi_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=88
export G923_EVENT=$(ls /dev/input/by-id/*G923*event-joystick | head -1)
echo $G923_EVENT

grep -n "INITIAL_HARDWARE_MAX_MAGNITUDE" ~/yopi_ws/src/oit/oit/collision_ffb_node.py
grep -n "_last_key\|_last_play" ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
sed -n 195,210p ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
grep -n "BENCH_HARDWARE_MAX_MAGNITUDE" ~/yopi_ws/src/oit/oit/collision_ffb_node.py
```

- `INITIAL_HARDWARE_MAX_MAGNITUDE = 0.25`（12/05に変更済み）
- `_last_key`/`_last_play`がある（連続方式）
- `FF_CONSTANT`の下が`0x4000,`
- `BENCH_HARDWARE_MAX_MAGNITUDE`は0.25以上

## 2. フェーズA：ベンチ静的、0.25、5000ms + 4秒

まず**最長の5000ms**で残留力を確認する。ここが通れば2000msはより安全。

```bash
ffset $G923_EVENT -g 100 -a 15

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
  -p bench_max_magnitude:=0.25 \
  -p max_magnitude:=0.25 \
  -p challenge_max_age_sec:=0.1 \
  -p challenge_rate_hz:=50.0 \
  -p watchdog_timeout_sec:=0.1 \
  -p device_path:=$G923_EVENT \
  -p effect_duration_ms:=5000
```

1. 車輪を浮かせる
2. box左、CRITICAL
3. `applied=0.25`、`pattern=1`、`direction=-1`、`fault=false`
4. 赤区間内で**連続して重い**か
5. コマンド停止（箱を外す/CLEAR）→ 力が消え、autocenter 15で戻るか
6. **Ctrl-C** → 力が残らないか
7. **USB切断**（可能なら）→ 力が残らないか

5000msで残留がなければ、次の2000msはより安全。

## 3. フェーズB：フィールド候補、2000ms + 1.5秒

`_last_key`の再play間隔を4.0→1.5へ。2000msのeffectが切れる前に再playする。

```bash
python3 - <<'PY'
from pathlib import Path
p=Path.home()/"yopi_ws/src/oit/oit/collision_ffb_backend.py"
s=p.read_text()
old='getattr(self, "_last_play", 0.0) < 4.0'
new='getattr(self, "_last_play", 0.0) < 1.5'
if old not in s: raise SystemExit("4.0 not found")
p.write_text(s.replace(old,new,1)); print("patched to 1.5")
PY
python3 -m py_compile ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
```

IMEで引用符が全角になる場合は、こちら:

```bash
echo ZnJvbSBwYXRobGliIGltcG9ydCBQYXRoCnA9UGF0aC5ob21lKCkvInlvcGlfd3Mvc3JjL29pdC9vaXQvY29sbGlzaW9uX2ZmYl9iYWNrZW5kLnB5IgpzPXAucmVhZF90ZXh0KCkKb2xkPSdnZXRhdHRyKHNlbGYsICJfbGFzdF9wbGF5IiwgMC4wKSA8IDQuMCcKbmV3PSdnZXRhdHRyKHNlbGYsICJfbGFzdF9wbGF5IiwgMC4wKSA8IDEuNScKaWYgb2xkIG5vdCBpbiBzOgogICAgcmFpc2UgU3lzdGVtRXhpdCgiNC4wIG5vdCBmb3VuZCIpCnAud3JpdGVfdGV4dChzLnJlcGxhY2Uob2xkLG5ldywxKSkKcHJpbnQoInBhdGNoZWQgdG8gMS41IikK | base64 -d > ~/patch_replay15.py
python3 ~/patch_replay15.py
python3 -m py_compile ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
cd ~/yopi_ws && colcon build --base-paths src --packages-select oit && source install/setup.bash
```

起動はフェーズAと同じで、`effect_duration_ms:=2000`にする。
- `applied=0.25`、赤区間内で連続か
- CLEAR/Ctrl-Cで残留なし
- 2000msの効果が切れる前に1.5秒で再playされているか（statusの`apply`継続）

## 4. フェーズC：低速度フィールド、0.25

**adapterはフィールドモードで再起動**する。`bench_mode=false`、`max_magnitude=0.25`。
`INITIAL_HARDWARE_MAX_MAGNITUDE=0.25`に変更済みなので、これで通る。

```bash
ros2 run oit collision_ffb_node --ros-args \
  -p output_mode:=hardware \
  -p freshness_mode:=challenge \
  -p hardware_armed:=true \
  -p challenge_hardware_armed:=true \
  -p hardware_initial_test_passed:=true \
  -p direction_enabled:=true \
  -p constant_direction_sign:=1.0 \
  -p autocenter:=15 \
  -p bench_mode:=false \
  -p max_magnitude:=0.25 \
  -p challenge_max_age_sec:=0.1 \
  -p challenge_rate_hz:=50.0 \
  -p watchdog_timeout_sec:=0.1 \
  -p device_path:=$G923_EVENT \
  -p effect_duration_ms:=2000
```

カメラ側（B config）:

```bash
cd ~/theta_ws
source /opt/ros/humble/setup.bash
source /home/matunuc/ffb/install/setup.bash
export PY=/home/matunuc/theta_ws/theta-env/bin/python3
export RUN_PY=$PY
export CFG=/home/matunuc/theta_ws/recordings/2026-11-24/ffb_policy_r01/configs/bird_eye_config_B.json
$RUN_PY src/run_field_experiment.py --config $CFG --record-dir recordings/2026-12-08/field_safety_r01/bird_eye_B --experiment-label ffb_B_field_safety_r01 --camera-device 0 --odom-topic /odom --allow-dirty-git --skip-tests
```

駆動（ハンコンPCの別ターミナル）:

```bash
ros2 launch ~/yopi_ws/kobuki_launch_no_ffb.py
```

1. 広い場所、低速（0.2〜0.3 m/s）、安全確認者、e-stop
2. box左、青い経路内、1.0〜1.2 m
3. **1〜2アプローチだけ**。最初のCRITICALで停止
4. 操作を妨げないか、意図しない操舵がないか
5. 手を離した/驚いたときに危険な動きがないか
6. 短時間のNASA-TLX、疲労

`applied=0.25`、`pattern=1`、`direction=-1`、`fault=false`を確認。

## 5. 合否

| 項目 | 合格条件 |
|---|---|
| ベンチ5000ms | 連続、CLEAR/Ctrl-C/USBで残留なし |
| ベンチ2000ms | 連続、残留なし |
| 低速度フィールド | 意図しない操舵なし、操作を妨げない、疲労が小さい |
| status | applied 0.25、pattern 1、direction -1、fault false（主区間） |
| token | `unknown_receiver_token`が主区間で出ない |

- **合格** → 0.25をフィールド上限として維持。`INITIAL_HARDWARE_MAX_MAGNITUDE=0.25`は変更済み。日報・計画書に承認根拠を記録。
- **ベンチで残留** → 即中止。watchdog/停止経路を確認。0.25は使わない。
- **フィールドで操作を妨げる/危険** → 0.20へ下げる、または0.05のまま。

## 6. 後片付け

- フィールド試験後は`max_magnitude=0.05`の通常起動に戻す。
- フェーズBの1.5秒再playを残すか、4秒に戻すかは、フィールド採用のdurationに合わせる。
- `ffset $G923_EVENT -a 15`でautocenterを戻す。

## 7. 注意

- 0.25は0.05の5倍。ベンチの静的試験を飛ばさない。
- フィールドは1〜2アプローチだけ。長時間の連続使用は疲労・発熱を見てから。
- 0.30以上は計画書の絶対上限を超えるため行わない。
- `unknown_receiver_token`が主区間で出るなら、フィールド採用前にtoken経路を直す。
