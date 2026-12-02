# 2026-12-03 カメラ＋KobukiのみのB方針dry-run

G923/ハンコンなしで、カメラ側のB方針（`side_direction`）を実カメラ・実Kobukiで確認する。
特に**箱が右のとき `direction=+1`**、**中央・デッドバンドで0**は12/02に未検証。
力覚は出ないが、カメラ→勾配→intentの写像と記録を検証できる。

## できること

1. カメラ側の`direction`/`gradient`/`normalized_magnitude`の確認（左・右・中央）
2. 実カメラでの箱位置`x_m`とside deadband 0.05 mの確認
3. preflight/unit testsを`--skip-tests`なしで通す確認
4. 記録CSV（`detections.csv`）とintent JSONLの整合

G923がないため、**relayのchallenge検証と`/collision/ffb_command`の転送は通らない**。
relayはreceiver challengeを要求するので、adapterなしではcommandは出ない。
今日の対象は**intentまで**。

## 0. 前提

- カメラPC（matunuc）で、Kobukiの`/odom`が出ていること。
- カメラが`/dev/video0`で開けること。
- G923の`handle`/`ffb_follow`は不要。Kobuki baseのみ。
- 走行は低速・広い場所・安全確認者・即停止。

## 1. 環境とテスト

```bash
cd ~/theta_ws
git pull
source /opt/ros/humble/setup.bash
source /home/matunuc/ffb/install/setup.bash
export PY=/home/matunuc/theta_ws/theta-env/bin/python3
export RUN_PY=$PY
export CFG=/home/matunuc/theta_ws/recordings/2026-11-24/ffb_policy_r01/configs/bird_eye_config_B.json

$RUN_PY -c "import PySide6, cv2, numpy, rclpy, oit_interfaces.msg; print('env ok')"
grep -n collision_ffb_cadence $CFG
grep -n collision_ffb_mapping_policy $CFG
grep -n collision_ffb_publish_enabled $CFG
grep -n collision_ffb_relay_enabled $CFG
```

`env ok`、`continuous`、`side_direction`、`1`、`1`を確認。

unit tests（`--skip-tests`なし）:

```bash
PYTHONPATH=src:$PYTHONPATH $RUN_PY -m unittest discover -s tests 2>&1 | tail -5
```

`OK (skipped=...)`でerrors=0なら、12/02のskip化が効いている。

## 2. intentロガー

別ターミナル（カメラPC）:

```bash
cd ~/theta_ws
source /opt/ros/humble/setup.bash
source /home/matunuc/ffb/install/setup.bash
mkdir -p recordings/2026-12-03/camera_dryrun
$RUN_PY Experimental_results/2026-12-03/scripts/log_ffb_topic.py \
  --topic /collision/ffb_intent \
  --type oit_interfaces/msg/CollisionFfbCommand \
  --output recordings/2026-12-03/camera_dryrun/intent.jsonl
```

## 3. カメラ＋relay

```bash
$RUN_PY src/run_field_experiment.py \
  --config $CFG \
  --record-dir recordings/2026-12-03/camera_dryrun/bird_eye_B \
  --experiment-label ffb_B_camera_dryrun \
  --camera-device 0 --odom-topic /odom \
  --allow-dirty-git
```

preflightがPASSし、GUIが開く。relayはchallenge待ちでcommandを出さないが、
`bird_eye`は`/collision/ffb_intent`をpublishし、ロガーが記録する。

## 4. 走行

Kobuki baseは通常どおり起動し、`/odom`を確認。G923のhandleは使わない。
駆動はキーボードteleop、または直接`/cmd_vel`:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

無ければ:

```bash
ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.15}, angular: {z: 0.0}}"
```

Ctrl-Cで停止。`/cmd_vel`のpublisherが1つであることを確認する。

### 条件

1. **箱なし**（ベースライン）
2. **箱左**：青い経路の左0.15〜0.20 m、前方1.0〜1.2 m
3. **箱右**：右0.15〜0.20 m、前方1.0〜1.2 m
4. **箱中央**：中心線±0.03 m（デッドバンド内）

各条件で低速前進し、WARNING/CRITICALが出たら停止。GUIのStart/Stop Recordingで記録。
`--record-dir`は新規。既存なら`bird_eye_B_r02`に変える。

## 5. 確認

`detections.csv`の列:

- `collision_ffb_direction`：箱左→**-1**、箱右→**+1**、中央→**0**
- `collision_ffb_gradient_raw` / `_normalized` / `_filtered`：左危険→正、右危険→負
- `collision_ffb_requested_magnitude`：WARNING 0.25 / CRITICAL 0.4
- `path_in_collision_corridor`：箱が経路内なら1
- `x_m`：箱の横位置（左が負）

intent JSONL:

```bash
python3 - <<'PY'
import json
from pathlib import Path
p=Path('recordings/2026-12-03/camera_dryrun/intent.jsonl')
for line in p.read_text().splitlines()[:5]:
    print(json.loads(line))
PY
```

## 6. 合否

| 項目 | 合格条件 |
|---|---|
| 箱左 | `direction=-1`、gradient正 |
| 箱右 | `direction=+1`、gradient負 |
| 箱中央 | `direction=0`（deadband 0.05 m内） |
| corridor | 箱が経路内で1 |
| cadence | `continuous` |
| fault | intent/記録に不正なし |

- 左/右/中央が期待どおりなら、カメラ側B方針は実カメラで成立。
- 右が`-1`になる、または中央で非0なら、`collision_ffb_side_deadband_m`と`x_m`の符号を確認。
- relay/commandはadapterが必要なので、次回ハンコンで確認する。

## 7. 注意

- 力覚は出ない。知覚の評価ではない。
- Kobukiの走行リスクは残る。低速・広い場所・安全確認者・即停止。
- `recordings/`はGit管理外。必要な集計だけ`Experimental_results/`へ。
- relayのchallengeを模擬する場合は、`CollisionFfbChallenge`のsession/token仕様を確認してから。今日の範囲外。
