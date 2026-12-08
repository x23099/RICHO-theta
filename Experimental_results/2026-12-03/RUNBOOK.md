# 2026-12-03 フィールド安全設計の確認手順（120ms + 50ms、0.05）

> **2026-12-08 追記：この手順は完了（0.25採用）。120ms/50msは定常力でパルスになるため、連続性の確認は[12/08のフィールド安全レビュー](../2026-12-08/RUNBOOK.md)を使う。**


12/02で定常力が実機で動いた（0.25 + autocenter 15）。ただしベンチでは
`effect_duration_ms=5000` と「同一値の再upload抑制（`_last_key`）」で動かしている。
これはベンチ専用で、計画書§7の**120msの有限effect + 50ms再トリガー**とは違う。

今日の目的は、**0x4000修正後なら120ms + 50ms再uploadでも動くか**を0.05で確認し、
動けば計画書どおりの安全設計に戻すこと。動かなければ500ms程度のフォールバックを検討する。

> 0.05は11/24時点で定常力が知覚しにくい値。今日の確認は**機構と安全**のためで、
> 知覚の確認ではない。フィールドの強度は別途、安全レビューで決める。

## 0. 安全条件

- **フィールド上限は0.05のまま**。0.25はベンチ専用。
- 車輪を浮かせた状態で最初の確認。接地は低速・広い場所・安全確認者・即停止。
- e-stopを手元に。異常な振動・発熱・ロックで即中止。
- `collision_ffb_node`と`ffb_follow`は排他（`/tmp/oit-g923-ffb-writer.lock`）。
- watchdog 0.1s、単一writer、fail-closedを維持する。

## 1. 前提の確認（ハンコンPC）

```bash
cd ~/yopi_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=88
export G923_EVENT=$(ls /dev/input/by-id/*G923*event-joystick | head -1)
echo $G923_EVENT

pgrep -af collision_ffb_node
pgrep -af ffb_follow
```

何も動いていない状態から始める。

**定常力の`0x4000`が入っているか**:

```bash
sed -n 195,210p ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
```

`FF_CONSTANT`の下が`0x4000,`であること。

## 2. モードA：計画書どおり（120ms + 50ms再upload）

`_last_key`の再upload抑制を外し、常にupload+playに戻す。12/02のパッチ前の
バックアップ`.bak_replay2`を使う。**一時的な切替**で、試験後に戻す。

```bash
cd ~/yopi_ws/src/oit/oit
cp collision_ffb_backend.py collision_ffb_backend.py.reuse
cp collision_ffb_backend.py.bak_replay2 collision_ffb_backend.py
python3 -m py_compile collision_ffb_backend.py
grep -n "MAX_EFFECT_DURATION_MS\|0x4000" collision_ffb_backend.py | head
cd ~/yopi_ws && colcon build --base-paths src --packages-select oit && source install/setup.bash
```

`MAX_EFFECT_DURATION_MS`が5000でも、起動パラメータ`effect_duration_ms=120`なら
120msで動く（5000は上限）。`0x4000`が入っていることを確認する。

起動:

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
  -p bench_max_magnitude:=0.05 \
  -p max_magnitude:=0.05 \
  -p challenge_max_age_sec:=0.1 \
  -p challenge_rate_hz:=50.0 \
  -p watchdog_timeout_sec:=0.1 \
  -p device_path:=$G923_EVENT \
  -p effect_duration_ms:=120
```

## 3. モードB：フォールバック（500ms + 再upload抑制）

モードAで力が出ない/断続的なら、12/02の再upload抑制版に戻し、durationを500msにする。

```bash
cd ~/yopi_ws/src/oit/oit
cp collision_ffb_backend.py.reuse collision_ffb_backend.py
python3 -m py_compile collision_ffb_backend.py
cd ~/yopi_ws && colcon build --base-paths src --packages-select oit && source install/setup.bash
```

起動はモードAと同じで、`effect_duration_ms:=500`にする。
`_last_key`は1秒ごとに再playするので、500msのeffectは途切れない。

## 4. カメラ側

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

`continuous` / `side_direction`であること。`triple`なら`nano $CFG`で変更。

駆動（ハンコンPCの別ターミナル）:

```bash
ros2 launch ~/yopi_ws/kobuki_launch_no_ffb.py
```

カメラ＋relay（カメラPC）:

```bash
$RUN_PY src/run_field_experiment.py --config $CFG --record-dir recordings/2026-12-03/field_safety_120ms/bird_eye_B --experiment-label ffb_B_field_safety_120ms --camera-device 0 --odom-topic /odom --allow-dirty-git
```

unit testsは12/02にskip化したので、`--skip-tests`は不要。`--allow-dirty-git`は
未追跡の`recordings/`がある場合に必要。

## 5. 測定

ハンコンPCの別ターミナル:

```bash
source /opt/ros/humble/setup.bash
source ~/yopi_ws/install/setup.bash
export ROS_DOMAIN_ID=88
ros2 topic echo /collision/ffb_status > ~/ffb_status_20261203_field_safety.log
```

1. 車輪を浮かせる
2. box左、青い経路内
3. アクセルでCRITICAL
4. `applied_magnitude=0.05`、`pattern=1`、`direction=-1`、`fault=false`
5. 手を離す/軽く添えて、**定常力が連続して感じられるか**（0.05なので弱い）
6. 箱を外してCLEAR → 力が消え、センターへ戻るか
7. Ctrl-C → 力が残らないか
8. USB切断（可能なら）→ 力が残らないか

## 6. 合否

| 項目 | 合格条件 |
|---|---|
| applied | 0.05（requested 0.25/0.4のクリップ） |
| pattern | 1（定常） |
| direction | -1（box左） |
| fault | false |
| 連続性 | モードA（120ms/50ms）で途切れず感じる |
| CLEAR | 力が消え、autocenter 15で戻る |
| Ctrl-C | 力が残らない |
| USB切断 | 力が残らない（可能なら） |

- **モードA合格** → 計画書どおりの120ms/50msを採用。ベンチの5000ms/`_last_key`は撤去。
- **モードA不合格、モードB合格** → 500ms + 再upload抑制を暫定採用。理由・影響・撤去条件を日報に記録し、恒久対応（`reuse_unchanged`パラメータ）を検討。
- **両方不合格** → 0.05では機構が成立しない。強度上限の見直し（安全レビュー）か、effect方式の再設計。

## 7. 後片付け

```bash
# モードAから戻す場合
cd ~/yopi_ws/src/oit/oit
cp collision_ffb_backend.py.reuse collision_ffb_backend.py
python3 -m py_compile collision_ffb_backend.py
cd ~/yopi_ws && colcon build --base-paths src --packages-select oit && source install/setup.bash
```

恒久対応: `reuse_unchanged`（bool）をnode/backendに追加し、ベンチだけTrue、
フィールドはFalseにする。バックアップの入れ替えは、このパラメータが入るまでの
一時手段とする。

## 8. 注意

- 0.05は知覚閾値以下かもしれない。今日の合否は**連続性と残留力**で判定する。
- フィールドの強度を上げる場合は、計画書§7の絶対上限と安全レビューが別途必要。
- 0.25はベンチ専用。フィールドの0.05は変えない。
