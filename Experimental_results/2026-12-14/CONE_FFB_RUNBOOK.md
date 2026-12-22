# コーンFFB 実機起動メモ（2026-12-14）

今日の実機で確定した構成・起動順・エラー対処。**次回はこの順で起動する**。
コーンが用意できず、publish経路の実機確認は未完了（§6）。

## 1. 構成（今日の実測）

| 役割 | PC | リポジトリ |
|---|---|---|
| 受信UI・relay・adapter・G923 | ハンコンPC（`hsr@hsr-Alienware-m16-R2`） | `~/yopi_ws/RICHO-theta` |
| 映像送信 | カメラPC | `~/theta_ws` |

- `ROS_DOMAIN_ID=88`（`env_ffb.sh`の既定）。
- **ハンコンPCに`~/theta_ws`は無い。** 受信UIは`~/yopi_ws/RICHO-theta`で起動する。
- 前回のUI起動実績（`~/.bash_history`）:
  - `--motion-python /home/hsr/yopi_ws/RICHO-theta/yolo-env/bin/python3`
  - `--motion-weights /home/hsr/Downloads/cone_distance_v03.pt`
  - `--motion-profile .../motion_profile_r01.json`
  - `--motion-target-roi 150 0 450 720`
  - `--motion-experimental-rigid-mount`

## 2. 起動順（重要）

1. 駆動（`start_drive.sh`）
2. adapter（`SOURCE=cone`）
3. status
4. relay（`--expected-source cone`）
5. **受信UI**
6. 映像送信（stream）

- **受信UIは送信より先に起動する。** 受信が後になると映像が遅れる（今日の実機メモ）。
- statusは**adapterの後**。先に起動するとトピック型が分からず失敗する（§4-1）。
- 起動前に`ros2 node list | grep collision_ffb`で古い`/collision_ffb_node`・
  `/collision_ffb_intent_relay`が残っていないこと（§4-2, §4-4）。

## 3. コマンド

### 3.1 準備（1回だけ）

```bash
cd ~/yopi_ws/RICHO-theta
git pull
cp scripts/ffb/hand/start_adapter.sh ~/yopi_ws/start_adapter.sh
chmod +x ~/yopi_ws/start_adapter.sh
grep -n expected_source ~/yopi_ws/start_adapter.sh
grep -c "cone-ffb-publish" src/driver_cone_ffb_intent_log.py
```

### 3.2 駆動

```bash
bash ~/yopi_ws/start_drive.sh
```

### 3.3 adapter（別ターミナル）

```bash
source ~/yopi_ws/env_ffb.sh
SOURCE=cone BENCH=true MAG=0.25 DURATION=2000 bash ~/yopi_ws/start_adapter.sh
```

確認（さらに別ターミナル）:

```bash
ros2 node list | grep collision_ffb
ros2 param get /collision_ffb_node expected_source
```

### 3.4 status

```bash
bash ~/yopi_ws/start_status.sh ~/ffb_status_$(date +%Y%m%d)_cone.log
```

### 3.5 relay（UIと同じPC）

```bash
cd ~/yopi_ws/RICHO-theta
source ~/yopi_ws/env_ffb.sh
python3 src/collision_ffb_relay.py --expected-source cone \
  --intent-max-age-sec 0.1 --challenge-max-age-sec 0.1
```

UIと同時に使うなら、UIのターミナルでバックグラウンド起動して終了時に止める:

```bash
python3 src/collision_ffb_relay.py --expected-source cone \
  --intent-max-age-sec 0.1 --challenge-max-age-sec 0.1 \
  > ~/relay_cone.log 2>&1 &
RELAY_PID=$!
```

### 3.6 受信UI（乾式）

**記録ディレクトリは毎回新規**。`recordings/2026-12-14/cone_motion_live_r01`と
`cone_intent_live_r01`は12/14で使用済みなので、次回は`_r02`などにする
（既存ディレクトリがあると起動が拒否される）。

```bash
cd ~/yopi_ws/RICHO-theta
source ~/yopi_ws/env_ffb.sh
export THETA_UI_PYTHON="$(command -v python3)"
export THETA_YELLOW_S_MIN=170
GPU_PY=$HOME/yopi_ws/RICHO-theta/yolo-env/bin/python3
WEIGHTS=$HOME/Downloads/cone_distance_v03.pt
ls -l "$GPU_PY" "$WEIGHTS"
```

`ls`が通ってから、**1行**で（ディレクトリ名は新規のものに置換）:

```bash
bash src/start_theta_receive_rtc.sh --motion-distance --motion-python "$GPU_PY" --motion-weights "$WEIGHTS" --motion-profile Experimental_results/2026-11-09/cone_motion_evaluation_r01/prepared_r01/motion_profile_r01.json --motion-output-dir recordings/2026-12-14/cone_motion_live_r02 --motion-target-roi 150 0 450 720 --motion-experimental-rigid-mount --cone-ffb-intent-dir recordings/2026-12-14/cone_intent_live_r02 --cone-ffb-calibration Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json
```

### 3.7 受信UI（ベンチ、publishあり）

§3.6の末尾に2つ足す。ディレクトリはさらに新規（`_r03`など）。

```
--cone-ffb-publish --cone-ffb-source cone
```

`env_ffb.sh`をsourceした状態で起動すること（`oit_interfaces`が無いと
`Cone FFB publish startup failed`で終了する）。

### 3.8 映像送信（最後）

```bash
cd ~/theta_ws
bash src/start_theta_stream_rtc.sh --motion-native --receiver-ip <ハンコンPCのIP>
```

## 4. 今日出たエラーと対処

| # | 症状 | 原因 | 対処 |
|---|---|---|---|
| 1 | `Could not determine the type for the passed topic` | adapter停止中にstatus開始 | adapter→statusの順。2〜3秒待って再実行 |
| 2 | `another force-feedback writer already owns /tmp/oit-g923-ffb-writer.lock` | 旧adapterが残っている | `pkill -INT -f collision_ffb_node` → `ros2 node list`で消えたのを確認してから起動 |
| 3 | `expected_source`が`bird_eye` | スクリプト更新前のプロセスが動いている | スクリプトを`cp`した後に**adapterを再起動**し、`ros2 param get`で`cone`を確認 |
| 4 | `/collision_ffb_intent_relay`が`pkill`しても消えない | 別ホスト（カメラPC）のrelay。`ps`に出ない | カメラPCで`pkill -INT -f run_field_experiment`、`pkill -INT -f collision_ffb_relay` |
| 5 | `bash: src/start_theta_receive_rtc.sh: No such file or directory` | cwdが`~/yopi_ws` | `cd ~/yopi_ws/RICHO-theta` |
| 6 | `no_candidate`、`CONE INTENT ... not_evaluated` | コーンがROI外／色がオレンジ／2.0 m超 | 画面中央（native x=150〜450）・1.0〜1.5 mに**黄色**コーン。カメラは動かさない |
| 7 | 複数行ペーストが崩れる | バックスラッシュ継続が混ざる | UIは1行コマンドで貼る |
| 8 | 新しい端末で`$GPU_PY`等が空 | exportは端末ごと | `env_ffb.sh`のsourceとexportをやり直す |
| 9 | `pkill -f collision_ffb_relay`が効かない | ノード名は`collision_ffb_intent_relay` | `pkill -INT -f collision_ffb_intent_relay`（同一ホストの場合） |

## 5. 確認

- `ros2 node list | grep collision_ffb` → `/collision_ffb_node`のみ（relayは§3.5の1つだけ）
- `ros2 param get /collision_ffb_node expected_source` → `cone`
- statusに`applied_magnitude`などのブロックが流れる
- UIの距離欄が`no_candidate`から距離表示に変わる

## 6. 今日の結果（2026-12-14）

- 受信UIは起動し、映像表示まで確認。
- コーンを用意できず、`no_candidate`のまま。`CONE INTENT`は`not_evaluated`。
- コーンpublish経路（`--cone-ffb-publish`）の実機確認は**次回**。
- 青箱N/M/Bパイロットは[README.md](README.md)のとおり完了（Bは成立、指標に課題）。

## 7. 注意

- 0.25はフィールド承認済み。ベンチは車輪を浮かせる。
- `--cone-ffb-publish`は確定intentのみ出力。中央（|left|≤0.05）は無出力。
- 0.5秒ホールドと0.5秒staleはブリッジ側。
- カメラを動かしたら横位置の再校正が必要。
- 強度は0.25で一定（WARNING/CRITICALの要求はクランプ）。

## 8. 終了時の片付け

1. 受信UI: ウィンドウを閉じる（`cone_ffb_intent_summary.json`が書かれる）
2. relay: `kill $RELAY_PID`（バックグラウンド起動した場合）
3. adapter: `Ctrl-C`
4. status: `Ctrl-C`
5. カメラPC: `ros2 node list | grep collision_ffb`が空であること。
   残っていれば`run_field_experiment`/`collision_ffb_relay`/`bird_eye.py`を止める（§4-4）

## 9. 2026-12-16 実機で追加になった注意

実機検証の結果は[2026-12-16/README.md](../2026-12-16/README.md)。
ベンチ（左右・中央・CRITICAL・HOLD）と低速フィールド（左1.80秒/右2.32秒、applied 0.25、fault 0）は成立。

- **ROI内は候補1本だけ**にする。背景の黄色コーン・オレンジ機材が入ると
  `ambiguous_front_cones`で距離が保留され、無出力になる（`RANGE EXPERIMENT: WITHHELD`）。
- 人がコーンを持って動かすと`colour_contour_reaches_roi_edge`や
  `insufficient_upper_body_colour_evidence`で保留になる。
- **adapterを再起動するとstatusの`ros2 topic echo`が止まる**。
  adapter再起動後はstatusを再実行する。フィールドは別ファイル
  （例: `~/ffb_status_YYYYMMDD_cone_field.log`）にする。
- 中央は見た目の画面中央ではなく**青い経路の中心線**。`dir=+0`で無出力。
- UIの`pub=`は要求値。CRITICALの`0.40`はadapterの上限で`applied 0.25`になる。
- 受信UIの記録ディレクトリは毎回新規（12/16は`cone_motion_live_r01`・`cone_intent_live_r01`と`_r02`を使用済み）。

## 10. 2026-12-19 実機で追加になった注意（通過課題セルフパイロット・ゲート修正）

結果は[2026-12-19/README.md](../2026-12-19/README.md)。

- **方向ゲート修正（`323bae4`）**: 3件の同じ側が0.5秒以内で確定。`CLEAR/PATH`（不活性）や
  単発の無効スナップショットは**サンプルを消さず数えないだけ**。0.5秒を超えると失効。
  反対側が混ざれば3件の新サンプルが必要。中央（|left|≤0.05）は方向0・無出力のまま。
- **通過課題は早期回避で警告が出ない**。ドライバーがコーンを見て先に切ると予測経路がコーンから離れる。
  警告を出したい場合はコーンをレーンの右0.15〜0.18 m、ドライバーは警告まで点線を維持する。
  出ない試行は`left_m`（|left|≤0.277がcorridor）・range・risk_levelをJSONLで確認。
- **statusはadapter起動後に開始**し、`grep -c applied_magnitude <ログ>`が増えるのを確認してから走行する。
  adapterを再起動したらstatusも再実行。2026-12-19のr05は`topic does not appear...`のまま空だった。
- ゲート修正後も、WARNINGサンプルが1件だけの試行と中央のコーンは無出力（設計どおり）。
- 2026-12-19は`cone_motion_live_r01..r06`・`cone_intent_live_r01..r06`を使用済み。

## 11. 2026-12-19 追記：V条件（振動のみ）とラダー

- `--cone-ffb-mode vibration`（要 `--cone-ffb-publish`）: 抵抗と同じ確定アラート（confirmedのWARNING/CRITICAL）を
  **direction 0・continuous**でpublish → adapterが周期振動を警告中ずっと出す（0.5秒ホールドも同じ）。
- 実機の振動振幅はadapterの`MAG`でクランプ（requested 0.25/0.40 → applied=MAG）。
- ベンチラダーのコマンド一式とr07の経緯は [VIBRATION_LADDER.md](../2026-12-19/VIBRATION_LADDER.md)。
- 2026-12-19は`cone_motion_live_r07`・`cone_intent_live_r07`を使用済み（次は`_r08`）。

## 12. 2026-12-22 追記：L字コース・レーン幅1.0 m・poseロガー

- コース: **L字（直線2.0 m＋90°左折＋直線2.0 m）、レーン幅1.0 m**（両側テープ、非黄色）。
  各直線にコーン1本（区画1=右、区画2=左、中心から0.15〜0.18 m、各区画スタートから約1.5 m）。
  1周=2ハザード、4周/条件=8アプローチ。
- **2つ目のコーンが開始時にROI（x=150〜450）に入ると`ambiguous_front_cones`で警告が出ない**。配置後にUIで確認。
- **レーン逸脱用poseロガー**（計測専用、制御・FFBなし）: ハンコンPCの別ターミナルで走行中に実行。
  ```bash
  cd ~/yopi_ws/RICHO-theta
  source ~/yopi_ws/env_ffb.sh
  python3 src/log_odom_pose.py --out ~/odom_YYYYMMDD_<条件>.csv
  ```
  - `/odom`の`x_m,y_m,yaw_rad,vx_mps,wz_radps,t_mono`をCSVに記録。`t_mono`は同じPCのUI intentログの`recorded_at_sec`と同じ単調時計。
  - 終了はCtrl-C（ファイルは行ごとにflush）。

