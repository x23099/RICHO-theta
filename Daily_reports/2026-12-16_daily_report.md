# 2026-12-16 日報：コーンFFBのpublish経路を実機検証（ベンチ・低速フィールド）

## 1. 到達点

1. **コーンFFBのpublish経路が実機で成立**。受信UI（`--cone-ffb-publish`）→ relay（`source=cone`）→ adapter（`expected_source=cone`）→ G923。
2. **ベンチ**: 右コーン→`direction=+1`、左コーン→`-1`、applied 0.25、CRITICAL（要求0.40→実機0.25）、中央は無出力、停止で解放、fault 0。
3. **低速フィールド**: 左**1.80秒連続**（`-1`）、右**2.32秒連続**（`+1`）、WARNING、applied 0.25、fault 0、左右とも力あり、中央は無出力。
4. **0.5秒ホールド**は録画で`WARNING HOLD warming_up`等のHOLD表示を確認。
5. **運用上の知見**:
   - ROI内は候補1本だけ。背景の黄色コーン・オレンジ機材があると`ambiguous_front_cones`で距離保留→無出力。
   - **adapter再起動でstatusの`ros2 topic echo`が止まる**。再起動後にstatusを再実行する。
   - 中央は見た目の画面中央ではなく**青い経路の中心線**。`dir=+0`で無出力。
   - UIの`pub=`は要求値。CRITICALの0.40は実機`applied 0.25`。
6. **残課題**: フィールドはWARNINGのみ（低速度の距離閾値）。強度段階化（WARNING/CRITICALとも0.25）は未着手。

## 2. 作業条件・Git状態

- 作業日は2026-12-16。学校でカメラ・Kobuki・G923・コーンを使用。
- ハンコンPC: `hsr-Alienware-m16-R2`、リポジトリ`~/yopi_ws/RICHO-theta`（HEAD `cd7cc5d`）。受信UI・relay・adapter・G923は同じPC。
- カメラPC: `matunuc-NUC13ANHi5:~/theta_ws`（映像送信`--motion-native`）。
- `ROS_DOMAIN_ID=88`。0.25はフィールド承認済み（`BENCH=false`で使用）。
- 校正: `Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json`（カメラは動かしていない）。
- 生データは`~/Downloads`（statusログ2本、スクリーンキャスト3本、motion/intentログのtar 4本）、Git管理外。
- 受信UIのintent JSONL/summary（`cone_intent_live_r01`・`_r02`）とmotionログ（`cone_motion_live_r01`・`_r02`）を回収済み。
- 本日分の日報・代表資料・runbook追記をcommit/pushする（コード変更なし）。

## 3. 実施内容

### 3.1 準備と起動（17:00〜17:16）

- ハンコンPCで`git pull`（`cd7cc5d`）、`start_adapter.sh`を再コピー、残りノードなしを確認。
- 駆動 → adapter（`SOURCE=cone BENCH=true MAG=0.25 DURATION=2000`）→ status → relay（`--expected-source cone`）→ 受信UI（`_r01`、`--cone-ffb-publish --cone-ffb-source cone`）→ 映像送信。
- コーンをROI（native x=150〜450）に置くと`0.754 m`で検出。速度0では`CLEAR invalid_snapshot`（正常）。

### 3.2 ベンチ（17:16〜17:28、車輪浮かせ、`BENCH=true`）

- 右コーン（+1）: 17:16:35〜17:17:32、17:27:40〜17:27:58。
- 左コーン（-1）: 17:20:40〜17:21:29、17:26:37〜17:27:28。
- 中央: 無出力（操作者確認）。
- 一度だけオレンジの機材がROIに入り`ambiguous_front_cones`になったが、退避で解消。

### 3.3 フィールド（17:49〜18:15、車輪接地、`BENCH=false`）

- 17:37頃、受信UIを誤って閉じたため`_r02`で再起動（変数と`env_ffb.sh`を再設定）。
- 17:49、adapterを`BENCH=false`で再起動。このときstatusの`ros2 topic echo`が終了し、以降のフィールドログが欠落。
- 17:49の走行: 背景の黄色コーンがROI内にあり`ambiguous_front_cones` → 距離保留 → **無出力**。
- 17:55の走行: 背景コーンを退避。距離表示、右（+1）・左（-1）で警告・力あり、中央は無出力（操作者、録画）。
- 18:13〜18:15: statusログを`ffb_status_20261216_cone_field.log`で再起動し、左右1回ずつ再走行してログ取得。

## 4. 定量結果

### 4.1 ベンチ（measured、`ffb_status_20261216_cone.log`）

17:04:18〜17:28:27、36208ブロック。

| 項目 | 値 |
|---|---|
| active frame | 3518 |
| applied | **0.25で一定**（requested 0.25: 2669／0.40: 849） |
| pattern | 1（定常） |
| direction | +1: 1623／-1: 1895 |
| reason | ttc_warning: 2669／ttc_critical: 849 |
| fault | **0** |
| 区間数 | 23（最長18.08秒、17:27:40〜17:27:58、+1） |

### 4.2 フィールド（measured、`ffb_status_20261216_cone_field.log`）

18:13:48〜18:15:46、2967ブロック、active 105 frame、fault 0。

| 区間 | 時刻 | 長さ | direction | applied | reason |
|---|---|---:|---|---:|---|
| 左 | 18:15:04.696〜18:15:06.496 | **1.80 s** | **-1** | 0.25 | ttc_warning |
| 右 | 18:15:32.696〜18:15:35.016 | **2.32 s** | **+1** | 0.25 | ttc_warning |

17:55の走行（ログ欠落）の録画フレーム:

| 画面 | range | 表示 |
|---|---:|---|
| 右 | 0.706 m | `CONE FFB: pub=0.25 dir=+1 WARNING CONFIRMED` |
| 左 | 0.883 m | `CONE FFB: pub=0.25 dir=-1 WARNING CONFIRMED` |
| ベンチ右 | 0.662 m | `CONE FFB: pub=0.40 dir=+1 CRITICAL CONFIRMED` |

### 4.3 検出・保留の内訳（measured、録画）

- `ambiguous_front_cones`: 17:49、背景の黄色コーンがROI内。無出力の原因。
- `colour_contour_reaches_roi_edge`: 人がコーンを持って動かした時。
- `insufficient_upper_body_colour_evidence`: フィールドで一時的に観測（距離保留）。
- 速度0の間は`CLEAR invalid_snapshot`（経路が空、正常）。

motion distanceログの集計（`cone_motion_summary_20261216.csv`）:

| 項目 | ベンチ r01 | フィールド r02 |
|---|---:|---:|
| frame | 37262 | 77084 |
| 距離あり | 27018（72.5%） | 52033（67.5%） |
| range 最小/中央/最大 | 0.648 / 0.736 / 1.034 m | 0.652 / 0.985 / 3.87 m |
| `ambiguous_front_cones` | 9379 | 13163 |
| `no_candidate` | 52 | 10625 |
| `colour_contour_reaches_roi_edge` | 135 | 604 |
| `insufficient_upper_body_colour_evidence` | 403 | 162 |

intentログの集計（`cone_intent_summary_20261216.csv`）:

| 項目 | ベンチ r01 | フィールド r02 |
|---|---:|---:|
| records | 30107 | 62274 |
| confirmed | 2784 | 316 |
| intent direction -1 / 0 / +1 | 1430 / 27323 / 1354 | 76 / 61958 / 240 |
| publish calls / failures | 36208 / **0** | 65485 / **0** |
| hold（記録数） | 534 | 132 |
| 公開したWARNING -1 / +1 | 1022 / 1484 | 132 / 316 |
| 公開したCRITICAL -1 / +1 | 803 / 9 | 0 / 0 |
| publish-active区間 | 23（合計139.8秒） | 9（合計18.76秒） |
| queue drops / error | 0 / null | 0 / null |

- ベンチのpublish calls 36208はstatusログのブロック数36208と一致。
- フィールドのpublish-active 9区間のうち、最後の2区間（左1.80秒、右2.32秒）が18:13〜18:15のstatusログと一致。
  残り7区間（17:36の右2.48/3.44秒、17:55の右2.44/2.40秒、左1.48/0.48/1.92秒）はstatusログが欠落していた時間帯の分を補完する。
  17:49の`ambiguous_front_cones`の走行ではpublish-activeなし。

## 5. 判断

1. **コーンFFBのpublish経路を採用**。ベンチで左右・中央・CRITICAL・ホールド・fault 0、フィールドで左右のWARNING連続を確認。
2. **ROI内は候補1本**を運用条件とする（runbookに追記）。
3. **adapter再起動後はstatusを再実行**する（runbookに追記）。
4. 低速度の距離閾値と強度段階化は未解決のまま。フィールドはWARNINGのみでCRITICALはベンチのみ。
5. コーンの実機確認は完了したので、次はプロトコル（通過課題・Δyaw）か、青箱の予備3名へ進める。

## 6. 未解決・次回

1. **低速度の距離閾値**: 2.0 mはTTC>4 sでPATH。0.3 m/sではCRITICALが0.6 m付近。
2. **強度の段階化**: WARNING/CRITICALともapplied 0.25。
3. **横位置校正点の追加**: ±0.15/±0.35、1.2/1.8 m。
4. **`challenge_max_age_sec`**: 実機configは0.06、設計は0.1。
5. （完了）受信UIのintent JSONL/summary、motionログを回収・集計。
6. **青箱の通過課題＋Δyaw**の予備3名。
7. カメラPCのunit test 1件（未解決）。

## 7. 成果物

- [実験メモ](../Experimental_results/2026-12-16/README.md)
- [代表資料](../Experimental_results/2026-12-16/report_assets/README.md)（status集計、画面フレーム3点）
- [status集計CSV](../Experimental_results/2026-12-16/cone_ffb_status_summary_20261216.csv)・[セグメントCSV](../Experimental_results/2026-12-16/cone_ffb_segments_20261216.csv)
- [解析スクリプト](../Experimental_results/2026-12-16/summarize_cone_status.py)
- [起動手順・注意](../Experimental_results/2026-12-14/CONE_FFB_RUNBOOK.md)（§9を追記）
