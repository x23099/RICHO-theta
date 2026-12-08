# 2026-12-05 ベンチ強度ラダー（0.10/0.15/0.20/0.25、autocenter 15）

> **2026-12-08 追記：この手順は完了（0.25採用）。120ms/50msは定常力でパルスになるため、連続性の確認は[12/08のフィールド安全レビュー](../2026-12-08/RUNBOOK.md)を使う。**


フィールド強度の安全レビュー用。12/05のフィールド安全試験（0.05、120ms/50ms）は
「弱いが感じる、残留なし」で合格。次に、**同じ120ms/50msの機構**で強度だけを上げ、
知覚できるが操作を妨げない値を探す。

- 対象：ベンチ（車輪を浮かせた静的試験）
- 機構：`effect_duration_ms=120`、`_last_key`抑制なし（50Hz再upload）
- autocenter：15
- 強度：0.10 / 0.15 / 0.20 / 0.25
- 0.25は計画書§7の絶対上限。0.30以上は行わない。

## 0. コード状態の確認

12/05のフィールド安全試験はモードA（`_last_key`なし）で実施した。その後
`reuse`版に戻している場合は、フィールド機構に戻す。

```bash
cd ~/yopi_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=88
export G923_EVENT=$(ls /dev/input/by-id/*G923*event-joystick | head -1)
echo $G923_EVENT

grep -n "_last_key" ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
sed -n 195,210p ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
grep -n "BENCH_HARDWARE_MAX_MAGNITUDE" ~/yopi_ws/src/oit/oit/collision_ffb_node.py
```

- `_last_key`が出ない → フィールド機構（そのまま）
- `_last_key`が出る → フィールド機構に戻す:
  ```bash
  cd ~/yopi_ws/src/oit/oit
  cp collision_ffb_backend.py collision_ffb_backend.py.reuse
  cp collision_ffb_backend.py.bak_replay2 collision_ffb_backend.py
  python3 -m py_compile collision_ffb_backend.py
  cd ~/yopi_ws && colcon build --base-paths src --packages-select oit && source install/setup.bash
  ```
- `FF_CONSTANT`の下が`0x4000,`であること。
- `BENCH_HARDWARE_MAX_MAGNITUDE`が0.25以上であること。

## 1. カメラ側（B config）

```bash
cd ~/theta_ws
source /opt/ros/humble/setup.bash
source /home/matunuc/ffb/install/setup.bash
export PY=/home/matunuc/theta_ws/theta-env/bin/python3
export RUN_PY=$PY
export CFG=/home/matunuc/theta_ws/recordings/2026-11-24/ffb_policy_r01/configs/bird_eye_config_B.json

grep -n collision_ffb_cadence $CFG
grep -n collision_ffb_mapping_policy $CFG
```

`continuous` / `side_direction`を確認。

```bash
$RUN_PY src/run_field_experiment.py --config $CFG --record-dir recordings/2026-12-05/bench_magnitude_r01/bird_eye_B --experiment-label ffb_B_bench_magnitude_r01 --camera-device 0 --odom-topic /odom --allow-dirty-git --skip-tests
```

unit testsの1件が未解決なので`--skip-tests`。GUIでboxを青い経路の左0.15〜0.20 m、
前方1.0〜1.2 mに置く。

## 2. 各強度の起動（ハンコンPC）

強度ごとにadapterを再起動する。`max_magnitude`だけ変える。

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
  -p max_magnitude:=0.10 \
  -p challenge_max_age_sec:=0.1 \
  -p challenge_rate_hz:=50.0 \
  -p watchdog_timeout_sec:=0.1 \
  -p device_path:=$G923_EVENT \
  -p effect_duration_ms:=120
```

`max_magnitude`を0.10 → 0.15 → 0.20 → 0.25へ。`bench_max_magnitude`は0.25固定。

## 3. 測定（各強度）

別ターミナルでstatusログ:

```bash
source /opt/ros/humble/setup.bash
source ~/yopi_ws/install/setup.bash
export ROS_DOMAIN_ID=88
ros2 topic echo /collision/ffb_status > ~/ffb_status_20261205_m010.log
```

1. 車輪を浮かせる
2. box左、青い経路内
3. アクセルでCRITICAL
4. `applied_magnitude`が設定値（0.10/0.15/0.20/0.25）であること
5. 手を離す/軽く添えて、**強さ1〜5**と**方向の分かりやすさ1〜5**
6. コマンドを止めて、**残留力**と**CLEAR時の戻り**
7. ログを止め、adapterを止めて次の強度へ

強度ごとに`ffb_status_20261205_m010.log`などの名前で保存。

## 4. 記録

`record_2026-12-05.csv`に記入。

| magnitude | applied | 強さ1-5 | 方向1-5 | 残留 | CLEAR戻り | 備考 |
|---:|---:|---:|---:|---|---|---|
| 0.10 | | | | | | |
| 0.15 | | | | | | |
| 0.20 | | | | | | |
| 0.25 | | | | | | |

## 5. 判定

- **0.15で方向が分かり、操作を妨げない** → フィールド候補は0.15。
- **0.15が弱い** → 0.20。**0.20も弱い** → 0.25。
- **0.25が強すぎる/疲れる** → 0.20または0.15。
- 0.25が適正なら、フィールド上限を0.25へ上げる安全レビューに進む。
- 0.30以上は計画書の絶対上限を超えるため行わない。

## 6. 安全

- ベンチは車輪を浮かせる。接地する場合は低速・広い場所・安全確認者・即停止。
- 0.25は0.05の5倍。手を離したときの動きに注意。
- 異常な振動・発熱・ロックで即中止。
- 残留力があれば即中止し、watchdog/停止経路を確認。
- フィールドの0.05は、このレビューが終わるまで変えない。
