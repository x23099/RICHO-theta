# 予備実験・幾何確認 手順書（2026-12-22版）

対象: 卒論本実験の予備（幾何パイロット→素な被験者1名）。
条件・指標・コースの定義は [EXPERIMENT_DESIGN.md](../../2026-12-11/EXPERIMENT_DESIGN.md) を正とする。
フォーム類は [forms/](forms/) にある。

## 0. 要約（現行の決定）

| 項目 | 内容 |
|---|---|
| 条件（被験者内3条件） | **N**（FFBなし、乾式）/ **V**（振動のみ、direction 0・continuous、**MAG=0.20**）/ **R**（方向抵抗、continuous・direction ±1、0.25、2000ms+1.5s） |
| コース | L字: 直線2.0 m＋90°旋回＋直線2.0 m、レーン幅1.0 m、本番は壁（高さ70〜80 cm、黄・橙以外） |
| コーン | 区画1: 黄色・右0.18 m、区画2: 赤・左0.18 m。各区画スタートから約1.5 m（幾何パイロットで微調整） |
| 試行 | 1周=2ハザード（右1・左1）。**4周/条件＝8アプローチ**。条件ごとに練習1周（記録しない） |
| アンカー | 幾何アンカー: 前進中に `range_m / linear_mps ≤ 4.0 s` を最初に満たすフレーム（TTC 4秒点） |
| 主要指標 | **Δyaw_away**（アンカー後1.0 s − アンカー前0.5 s、コーンから離れる側を正） |
| 停止 | 区画2のコーンを通過し、区画2終端（コーンから約0.5〜1 m）で停止 |
| 安全 | 速度≤0.4 m/s（実走0.25〜0.3）、e-stop、安全確認者、当たりそうなら即停止 |
| ログ | intent JSONL、motion frames、adapter status、odom pose（`src/log_odom_pose.py`）、評定CSV |

## 1. 準備（毎回）

### 1.1 ハンコンPC

```bash
cd ~/yopi_ws/RICHO-theta
git pull
git log --oneline -1
source ~/yopi_ws/env_ffb.sh
ros2 node list | grep -E "collision_ffb|kobuki|twist_mux"
```

- `git log`が最新（`70ae46d`以降）
- 古いadapter/relayが残っていれば止める（`pkill -INT -f collision_ffb_node` など）

**T1: 駆動**（車輪は床、フィールド）
```bash
bash ~/yopi_ws/start_drive.sh
```

**T-odom: poseロガー**（走行中ずっと。条件・被験者ごとにファイル名を変える）
```bash
cd ~/yopi_ws/RICHO-theta
source ~/yopi_ws/env_ffb.sh
python3 src/log_odom_pose.py --out ~/odom_<日付>_<被験者ID>_<条件>.csv
```
- `Ctrl-C`で終了。`t_mono`は同じPCのUI intentログ`recorded_at_sec`と同じ単調時計

**T-sender（カメラPC）**（止まっていれば）
```bash
cd ~/theta_ws
bash src/start_theta_stream_rtc.sh --motion-native --receiver-ip <確認したIP>
```

### 1.2 コースと寸法

- L字コースを設置（壁が使える場合は壁。使えない間は仮の板など）。
- **実測してメモ**（壁設置時）: レーン幅（内側〜内側）、区画1・2の長さ、スタート→コーン1、コーナー→コーン2、コーン2→ゴール、コーンの左右オフセット、壁の高さ、旋回の向き。
- コーンは区画1=黄色（右）、区画2=赤（左）。

### 1.3 走行前の安全チェック（毎回）

- e-stopが届く位置、安全確認者の配置、周囲に人がいない。
- **直進チェック**: レーン上でごく低速に前進・後退し、まっすぐ進むか確認（12/22に片輪不調で定円弧になった事例）。曲がる場合は車輪・バッテリー・接続を確認してから実施。
- FFBの残留がないこと（前条件のあと停止していること）。

## 2. 幾何パイロット（乾式・被験者なし）

目的: コース配置と検出・警告・停止位置・poseログの確認。

**ハンコンPC**: 乾式UI（`--cone-ffb-publish`なし、新規ディレクトリ）
```bash
cd ~/yopi_ws/RICHO-theta
source ~/yopi_ws/env_ffb.sh
mkdir -p recordings/<日付>
export THETA_UI_PYTHON="$(command -v python3)"
export THETA_YELLOW_S_MIN=170
GPU_PY=$HOME/yopi_ws/RICHO-theta/yolo-env/bin/python3
WEIGHTS=$HOME/Downloads/cone_distance_v03.pt
```
```bash
bash src/start_theta_receive_rtc.sh --motion-distance --motion-python "$GPU_PY" --motion-weights "$WEIGHTS" --motion-profile Experimental_results/2026-11-09/cone_motion_evaluation_r01/prepared_r01/motion_profile_r01.json --motion-output-dir recordings/<日付>/geom_motion_01 --motion-target-roi 150 0 450 720 --motion-experimental-rigid-mount --cone-ffb-intent-dir recordings/<日付>/geom_intent_01 --cone-ffb-calibration Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json --show-bev
```
- `--show-bev` を付けると **bird_eye.py 風の構成**に切り替わる: 左に床面投影の俯瞰映像（`src/bird_eye_config.json` の較正値、ロボット外形・ガイド線・走行予測線・コーン検出マーカー・0.5 mスケールバー）、右上に正面映像（横画面を大きく）、右下（bird_eye.pyの魚眼映像の位置）にメーター。俯瞰は幅の約27%の左列・上下中央で、bird_eye.pyより小さめ。`--hide-motion-label` を併用すると画面下の黄色い測距・意図テキストを隠し、その分メイン表示が広がる（ログは継続）。既定は従来配置（俯瞰なし・黄色テキスト表示）のまま。
  幾何確認で使う。被験者実験（§3）では条件間で表示を揃えるため付けない（既定のまま）。
T-odomの出力は `~/odom_<日付>_geom.csv`。

**確認項目**:
1. スタート位置: `RANGE EXPERIMENT: 約1.5 m`（黄色コーン）。**`ambiguous_front_cones`が出ない**（赤コーンがROIに入っていない）。`WITHHELD`でもない。
2. 前進: `CONE INTENT (dry-run): dir=+1 ...` がTTCに応じて変化（WARNING/CRITICAL）。アンカー（TTC 4秒点）の手前に0.5秒分あるか。
3. コーン1を左へよけて通過 → 旋回 → 区画2で赤コーンが検出され `dir=-1`。旋回中に早すぎる警告が出ない。
4. 区画2終端で停止できる。壁と車体が干渉しない。
5. ログ（intent JSONL、motion、odom CSV）が取れている。
6. `--show-bev` で bird_eye.py 風の構成（左に床面投影の俯瞰映像、右上に正面映像、右下にメーター）になり、俯瞰にロボット外形・走行予測線・コーン検出時の位置マーカーと距離が表示される。3つは重ならない。
- 問題があればコーン位置・区画長・壁の遮蔽を調整。実測寸法をメモ。

## 3. 予備（素な被験者1名）

### 3.1 説明・同意・練習

- 実験の目的、3条件（N/V/R）とFFBの種類、手順、危険・中止基準、いつでも中止できること、データの扱いを説明し同意を得る。
- 練習: コーンなしでコースを2周（N・乾式で走行に慣れる）。
- 評定フォームの記入方法を説明。

### 3.2 条件順

`forms/condition_orders.csv` の6順から被験者に1つ割り当てる（被験者IDで事前に決める）。
例: S01 → `N,V,R` / S02 → `N,R,V` …。

### 3.3 条件ごとの起動

共通: T1駆動、T-odom（`--out ~/odom_<日付>_<ID>_<条件>.csv`）、カメラPC送信。
**UIは条件ごとに新規ディレクトリ**で起動し直す（`pilot_<条件>_motion` / `pilot_<条件>_intent`）。
terminalの環境変数（`THETA_UI_PYTHON`等）は3.2の共通設定を流用。

#### N条件（FFBなし・乾式）
- adapter/relayは不要（動いていてもUIがpublishしないので力は出ない）。
- UI:
```bash
bash src/start_theta_receive_rtc.sh --motion-distance --motion-python "$GPU_PY" --motion-weights "$WEIGHTS" --motion-profile Experimental_results/2026-11-09/cone_motion_evaluation_r01/prepared_r01/motion_profile_r01.json --motion-output-dir recordings/<日付>/pilot_N_motion --motion-target-roi 150 0 450 720 --motion-experimental-rigid-mount --cone-ffb-intent-dir recordings/<日付>/pilot_N_intent --cone-ffb-calibration Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json
```
（`--cone-ffb-publish`を付けない）

#### V条件（振動のみ・MAG=0.20）
- **adapter**（新ターミナル、フィールド）
```bash
source ~/yopi_ws/env_ffb.sh
SOURCE=cone BENCH=false MAG=0.20 DURATION=120 bash ~/yopi_ws/start_adapter.sh
```
- **status**（adapterの後、新ターミナル）
```bash
bash ~/yopi_ws/start_status.sh ~/ffb_status_<日付>_pilot_V.log
```
3秒後に `grep -c applied_magnitude ~/ffb_status_<日付>_pilot_V.log` が>0を確認。
- **relay**（新ターミナル）
```bash
cd ~/yopi_ws/RICHO-theta
source ~/yopi_ws/env_ffb.sh
python3 src/collision_ffb_relay.py --expected-source cone --intent-max-age-sec 0.1 --challenge-max-age-sec 0.1
```
- UI（`--cone-ffb-publish --cone-ffb-source cone --cone-ffb-mode vibration`、ディレクトリは`pilot_V_*`）:
```bash
bash src/start_theta_receive_rtc.sh --motion-distance --motion-python "$GPU_PY" --motion-weights "$WEIGHTS" --motion-profile Experimental_results/2026-11-09/cone_motion_evaluation_r01/prepared_r01/motion_profile_r01.json --motion-output-dir recordings/<日付>/pilot_V_motion --motion-target-roi 150 0 450 720 --motion-experimental-rigid-mount --cone-ffb-intent-dir recordings/<日付>/pilot_V_intent --cone-ffb-calibration Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json --cone-ffb-publish --cone-ffb-source cone --cone-ffb-mode vibration
```
- 確認: 画面に`CONE FFB: ... dir=+0 ... active=1`、statusに`applied_magnitude: 0.20`、`direction: 0`、`fault: false`。

#### R条件（方向抵抗・0.25）
- adapterを再起動（Vから切り替える場合）:
```bash
source ~/yopi_ws/env_ffb.sh
SOURCE=cone BENCH=false MAG=0.25 DURATION=2000 bash ~/yopi_ws/start_adapter.sh
```
- statusを新ファイルで再実行（adapter再起動で止まるため）:
```bash
bash ~/yopi_ws/start_status.sh ~/ffb_status_<日付>_pilot_R.log
```
- relayは動いていればそのまま（無ければ上と同じコマンドで起動）。
- UI（`--cone-ffb-mode`なし、ディレクトリは`pilot_R_*`）:
```bash
bash src/start_theta_receive_rtc.sh --motion-distance --motion-python "$GPU_PY" --motion-weights "$WEIGHTS" --motion-profile Experimental_results/2026-11-09/cone_motion_evaluation_r01/prepared_r01/motion_profile_r01.json --motion-output-dir recordings/<日付>/pilot_R_motion --motion-target-roi 150 0 450 720 --motion-experimental-rigid-mount --cone-ffb-intent-dir recordings/<日付>/pilot_R_intent --cone-ffb-calibration Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json --cone-ffb-publish --cone-ffb-source cone
```
- 確認: 画面に`CONE FFB: ... dir=±1 ./... active=1`、statusに`applied_magnitude: 0.25`、`direction: ±1`、`fault: false`。

（adapterを再起動したらstatusも必ず再実行する。adapterの出力に`expected_source=cone`が入っていること。）

### 3.4 走行（1条件 = 練習1周＋本番4周）

1. ロボットをスタート位置（レーン中心・進行方向）に置く。T-odomは走行中ずっと記録。
2. 操作者が合図 → 被験者はレーンに沿って前進（0.25〜0.3 m/s）。各コーンの手前で（警報が出たら）コーンから離れる側へよけて通過、区画2終端で停止。
3. 実験者は観察・記録（`forms/trial_notes`）。**コーン接触・壁接触**の有無も記録。危険なら即制止、e-stop。
4. ロボットを手でスタート位置へ戻す。次の周へ。
5. 練習1周のあと本番4周（8ハザード）。練習は解析に含めない。
6. 4周終わったら評定（`forms/rating_sheet_ja.md`またはCSV）。
   - NASA-TLX（6項目）、気づきやすさ1–5、距離感1–5、不快感1–5、コメント
7. UIを閉じてsummaryを書き出す。adapter/status/relayは次条件に合わせて継続または再起動。

### 3.5 条件間

- 休憩2〜3分。条件順に従い次の条件を3.3手順で開始。
- 3条件終了後、選好（`forms/preference_template.csv`、またはシートに記入）と自由記述。

## 4. 終了・回収

1. UIを閉じる（各条件のsummary）
2. T-odomを`Ctrl-C`
3. adapter・relay・status・カメラPC送信を`Ctrl-C`
4. ハンコンPC:
```bash
cd ~/yopi_ws/RICHO-theta/recordings/<日付>
for c in N V R; do tar cJf ~/Downloads/pilot_${c}_motion_<日付>.tar.xz pilot_${c}_motion; tar cJf ~/Downloads/pilot_${c}_intent_<日付>.tar.xz pilot_${c}_intent; done
cp ~/ffb_status_<日付>_pilot_*.log ~/Downloads/
cp ~/odom_<日付>_<ID>_*.csv ~/Downloads/
```
5. 評定・ノート・寸法メモを回収。
6. まとめてこのマシンの`~/Downloads`へコピー。

## 5. 解析への入力と解析スクリプト

- 条件ごとの intent JSONL / motion / status / odom CSV
- 評定CSV（NASA-TLX・気づき・距離感・不快感）／選好
- 試行ノート（介入・接触・注意点）
- 実測したコース寸法、条件順、被験者IDと条件の対応

解析は [analysis/README.md](analysis/README.md) の3スクリプト（オフライン、制御・FFB非接続）:
- `analysis/analyze_approaches.py`: intent JSONL → アプローチごとのΔyaw_away・回避開始・危険方向操作・最小横位置 → `approaches.csv`
- `analysis/lane_deviation.py`: odom pose CSV → 周回ごとのレーン逸脱（`--turn right`、`--skip-laps 1`）→ `lane.csv`
- `analysis/summarize_ratings.py`: 評定CSV・選好CSV → 条件別記述統計、Wilcoxon（Holm）、選好集計

## 6. うまく行かないときのチェック

| 症状 | 確認 |
|---|---|
| 警告が出ない | `ambiguous_front_cones`（2本目がROIに）／`no_candidate`／`range_m`／`left_m`／速度が0でないか／`confirmed` が立つか |
| 力が出ない（V/R） | statusの`applied_magnitude`・`direction`・`reason`。adapter再起動後にstatus再実行したか。`expected_source=cone`か。sourceが3者で揃っているか |
| 振動が途切れる | `--cone-ffb-mode vibration`を付けているか。`applied_magnitude`が出続けているか（continuous） |
| 開始時から警告 | 2本目のコーンがROIに入っている。壁・コーン位置を調整 |
| ロボットが曲がる | 直進チェック（1.3）。`/cmd_vel_joy`のangularが0か確認 |
| ログが空 | statusはadapter起動後に開始。UIを閉じてsummaryを書く。ディレクトリは毎回新規 |
| 壁に接触した | `trial_notes`の`wall_contact=1`。レーン逸脱（pose）とあわせて解析 |
