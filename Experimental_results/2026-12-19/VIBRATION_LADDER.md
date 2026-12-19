# 振動ラダー（V条件）ベンチ手順 — 再開用（2026-12-19記録）

次回ここから再開する。**コピペ用コマンド一式**と今日の経緯。

- 関連: [実験メモ](README.md)・[日報](../../Daily_reports/2026-12-19_daily_report.md)・[起動メモ](../2026-12-14/CONE_FFB_RUNBOOK.md)
- コード: `6b7c48d`（振動モード追加）→ **`6423791`**（振動を抵抗と同じ確定アラート・連続振動に修正）
- **別の日にやる場合の置換**: `2026-12-19`→その日付、`20261219`→その日付、`_r08`→その日の新しい連番（既存と重複しないこと、`recordings/<日付>/`は新規ディレクトリ）

## 0. 前提と今日の経緯

- V条件（振動型）＝ **抵抗と同じ確定アラート（confirmedのWARNING/CRITICAL）を direction 0 で出す**。
  adapterが `direction=0` のとき周期効果（FF_SQUARE, 28.6Hz）を出すので、警告が続く間ずっと振動する（continuous）。
  0.5秒ホールドも抵抗と同じ。
- 実機の振幅 = adapterの `MAG`（requested 0.25/0.40 は `MAG` にクランプされる）。→ ラダーは`MAG`を変える。
- 12/19のr07（`6b7c48d`時点、triple cadence・中央コーン）で分かったこと:
  - tripleは**警告に入った瞬間の3パルス（約0.2秒）だけ**で、警告が続いても再発振しない → 「来るときと来ないときの差」の原因。
  - コーンが中央でレベルがちらついた（19区間の大半が1レコード）。
  - appliedはMAGでクランプ: `MAG=0.05`→0.05、`MAG=0.10`→0.10（どちらも弱い）。0.15/0.25は未実施。
  - status: m005 6238ブロック・active 50・21バースト・fault 0、m010 1671ブロック・active 14・6バースト・fault 0。
  - → `6423791`で**連続振動（continuous・direction 0）＋抵抗と同じ確定トリガー**に変更。全2368テストOK。
- コーンは**普段のサイド位置（右0.15〜0.18 m）**に置いて評価する（中央はベンチの便宜上のテスト）。

## 1. 更新（ハンコンPC）

```bash
cd ~/yopi_ws/RICHO-theta
git pull
git log --oneline -1
```
→ `6423791`

## 2. 最初のMAG=0.05で起動（ハンコンPC）

**A: adapter**（新ターミナル、ベンチ）
```bash
source ~/yopi_ws/env_ffb.sh
SOURCE=cone BENCH=true MAG=0.05 DURATION=120 bash ~/yopi_ws/start_adapter.sh
```

**B: status**（adapterの後、新ターミナル）
```bash
bash ~/yopi_ws/start_status.sh ~/ffb_status_20261219_vib2_m005.log
```
3秒待って `grep -c applied_magnitude ~/ffb_status_20261219_vib2_m005.log` が>0を確認。

**C: relay**（新ターミナル）
```bash
cd ~/yopi_ws/RICHO-theta
source ~/yopi_ws/env_ffb.sh
python3 src/collision_ffb_relay.py --expected-source cone --intent-max-age-sec 0.1 --challenge-max-age-sec 0.1
```
`[INFO] Collision FFB relay started`を確認（開いたまま）。

**D: UI（振動モード、`_r08`）**（新ターミナル）
```bash
cd ~/yopi_ws/RICHO-theta
source ~/yopi_ws/env_ffb.sh
mkdir -p recordings/2026-12-19
export THETA_UI_PYTHON="$(command -v python3)"
export THETA_YELLOW_S_MIN=170
GPU_PY=$HOME/yopi_ws/RICHO-theta/yolo-env/bin/python3
WEIGHTS=$HOME/Downloads/cone_distance_v03.pt
```
```bash
bash src/start_theta_receive_rtc.sh --motion-distance --motion-python "$GPU_PY" --motion-weights "$WEIGHTS" --motion-profile Experimental_results/2026-11-09/cone_motion_evaluation_r01/prepared_r01/motion_profile_r01.json --motion-output-dir recordings/2026-12-19/cone_motion_live_r08 --motion-target-roi 150 0 450 720 --motion-experimental-rigid-mount --cone-ffb-intent-dir recordings/2026-12-19/cone_intent_live_r08 --cone-ffb-calibration Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json --cone-ffb-publish --cone-ffb-source cone --cone-ffb-mode vibration
```
ターミナルに `mode=vibration` を確認。

**E: カメラPC**（送信が止まっていれば）
```bash
cd ~/theta_ws
bash src/start_theta_stream_rtc.sh --motion-native --receiver-ip <確認したIP>
```

## 3. 走行（サイドのコーン）

1. 車輪は浮かせたまま（ベンチ）、コーンは**普段のサイド位置**（右0.15〜0.18 m、約2 m先）
2. 0.25〜0.3 m/sで直進 → 警告中**ずっと振動が続く**か確認
3. 画面: `CONE FFB: pub=0.25 dir=+0 WARNING active=1 ...`
4. 止める／よける → 0.5秒後に消える
5. 次のMAGへ

## 4. ラダー（0.05 → 0.10 → 0.15 → 0.25）

各MAGで:

1. adapterのターミナルで`Ctrl-C`
2. 起動し直す（`MAG`を変える）:
```bash
source ~/yopi_ws/env_ffb.sh
SOURCE=cone BENCH=true MAG=0.10 DURATION=120 bash ~/yopi_ws/start_adapter.sh
```
3. statusはadapter再起動で止まるので新ファイルで再実行:
```bash
bash ~/yopi_ws/start_status.sh ~/ffb_status_20261219_vib2_m010.log
```
（`m015` / `m025` に置換）
4. 2秒待ってから振動を出す

評定:

| MAG | statusファイル | 気づきやすさ 1–5 | 不快感 1–5 | メモ |
|---|---|---|---|---|
| 0.05 | `ffb_status_20261219_vib2_m005.log` | | | |
| 0.10 | `ffb_status_20261219_vib2_m010.log` | | | |
| 0.15 | `ffb_status_20261219_vib2_m015.log` | | | |
| 0.25 | `ffb_status_20261219_vib2_m025.log` | | | |

- 気づきやすさ: 1=ほぼ分からない、3=分かる、5=はっきり強い
- 不快感: 1=全く不快でない、5=非常に不快（12/14のcontinuous 0.05は22秒で不快と評価された。1試行の警告は1〜2秒程度）
- 0.05/0.10は前回tripleで弱かったので**continuousで再評価**、0.15/0.25は必須

## 5. 終了・回収

1. UIを閉じる（`cone_intent_live_r08/cone_ffb_intent_summary.json`）
2. relay・adapter・status・カメラPC送信を`Ctrl-C`
3. ハンコンPC:
```bash
cd ~/yopi_ws/RICHO-theta/recordings/2026-12-19
tar cJf ~/Downloads/cone_motion_live_r08_20261219.tar.xz cone_motion_live_r08
tar cJf ~/Downloads/cone_intent_live_r08_20261219.tar.xz cone_intent_live_r08
cp ~/ffb_status_20261219_vib2_m*.log ~/Downloads/
```
4. このマシンの`~/Downloads`へコピー

## 6. 次の判断

- ラダー結果からV条件のMAGを選ぶ（抵抗0.25と同程度に気づける・不快でない値）
- continuousが「ひたすら細かい」なら、パルス反復（例: 0.5秒ごとに3連）も選択肢
- 条件はN / V / Rの3条件（V=選んだ振動設定、R=0.25 continuous direction ±1）
