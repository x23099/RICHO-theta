# 2026-12-16 コーンFFB実機検証（ベンチ・低速フィールド）

本筋のコーンで、`cone_ffb_publish_bridge` → relay → adapter → G923 のpublish経路を初めて実機で動かした。
左右の方向・連続性・停止解放・中央無出力・fault 0をベンチと低速フィールドで確認した。

## 1. 構成

| 役割 | 場所 | 設定 |
|---|---|---|
| 受信UI | ハンコンPC `hsr`、`~/yopi_ws/RICHO-theta`（HEAD `cd7cc5d`） | `--cone-ffb-publish --cone-ffb-source cone`、`--motion-distance`、ROI `150 0 450 720` |
| relay | 同上（UIと同じPC） | `--expected-source cone --intent-max-age-sec 0.1 --challenge-max-age-sec 0.1` |
| adapter | 同上 | `SOURCE=cone`、ベンチ`BENCH=true`／フィールド`BENCH=false`、`MAG=0.25`、`DURATION=2000` |
| 映像送信 | カメラPC `~/theta_ws` | `start_theta_stream_rtc.sh --motion-native` |
| 校正 | `Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json` | カメラは動かしていない |

`ROS_DOMAIN_ID=88`、0.25はフィールド承認済み。ログは`recordings/2026-12-16/cone_motion_live_r01`・`cone_intent_live_r01`（〜17:28）と`_r02`（17:37〜）。

## 2. 時系列

| 時刻 | 内容 |
|---|---|
| 17:04〜17:28 | **ベンチ**（車輪浮かせ、`BENCH=true`）。右→左→中央を確認。statusログ`ffb_status_20261216_cone.log` |
| 17:37頃 | 受信UIを誤って閉じたため`_r02`で再起動。中央を再確認 |
| 17:49 | **フィールド**へ。adapterを`BENCH=false`で再起動（このときstatusの`ros2 topic echo`が停止し、フィールドのログが欠落） |
| 17:49 | 背景の黄色コーンがROI内にあり`ambiguous_front_cones` → 距離保留 → **無出力**（録画`17時49分22秒.webm`） |
| 17:55 | 背景コーンを除去。距離表示、右（+1）・左（-1）・中央（無出力）を確認。**左右とも力あり**（操作者） |
| 18:13〜18:15 | statusログを`ffb_status_20261216_cone_field.log`で再起動し、左右1回ずつ再走行してログ取得 |

## 3. ベンチ結果（measured、status）

`ffb_status_20261216_cone.log`（17:04:18〜17:28:27、36208ブロック）。

| 項目 | 値 |
|---|---|
| active frame | 3518 |
| applied | **0.25で一定**（requested 0.25が2669 frame、0.40が849 frame） |
| pattern | 1（定常） |
| direction | **+1 1623 frame／-1 1895 frame** |
| reason | ttc_warning 2669／ttc_critical 849 |
| fault | **0** |
| 区間 | 23（最長18.08秒、17:27:40〜17:27:58、+1） |

- 右コーン（+1）: 17:16:35〜17:17:32（区間0〜6）、17:27:40〜17:27:58（区間22、18.08秒、WARNING+CRITICAL）
- 左コーン（-1）: 17:20:40〜17:21:29（区間7〜14、最長14.20秒、CRITICALを含む）、17:26:37〜17:27:28（区間15〜21）
- 中央: 無出力（操作者が確認）。コード上は`|left|≤0.05`でdirection 0→未確定→CLEAR。
- 録画で`WARNING HOLD warming_up`等のHOLD表示を確認（ブリッジの0.5秒保持）。
- 画面の`pub=0.40`は要求値。実機は`applied 0.25`。

## 4. フィールド結果（measured、status）

`ffb_status_20261216_cone_field.log`（18:13:48〜18:15:46、2967ブロック）。

| 区間 | 時刻 | 長さ | direction | applied | reason | fault |
|---|---|---:|---|---:|---|---:|
| 左 | 18:15:04.696〜18:15:06.496 | **1.80 s 連続** | **-1** | 0.25 | ttc_warning | 0 |
| 右 | 18:15:32.696〜18:15:35.016 | **2.32 s 連続** | **+1** | 0.25 | ttc_warning | 0 |

- active 105 frame、`fault: false` 2967/2967。
- フィールドはWARNINGのみ（CRITICALはベンチで確認）。
- 17:55の走行（ログ欠落）も、録画と操作者の報告で左右の力と中央無出力を確認。
  録画フレーム: 右`+1` WARNING（range 0.706 m）、左`-1` WARNING（range 0.883 m）。

### 4.1 検出・保留の内訳（motion_distance_frames、measured）

受信UIの`--motion-output-dir`の`motion_distance_frames.jsonl`を集計（[CSV](cone_motion_summary_20261216.csv)）。
r01はベンチ（17:04〜17:28）、r02はフィールド（17:35〜18:19）。

| 項目 | ベンチ r01 | フィールド r02 |
|---|---:|---:|
| frame | 37262 | 77084 |
| 時間 | 1257 s | 2596 s |
| 距離あり | 27018（72.5%） | 52033（67.5%） |
| range 最小/中央/最大 | 0.648 / 0.736 / 1.034 m | 0.652 / 0.985 / 3.87 m |
| 候補1本 | 27830 | 53295 |
| 候補2本以上 | 9379 | 13163 |
| 候補0本 | 53 | 10626 |
| `ambiguous_front_cones` | 9379 | 13163 |
| `no_candidate` | 52 | 10625 |
| `colour_contour_reaches_roi_edge` | 135 | 604 |
| `insufficient_upper_body_colour_evidence` | 403 | 162 |
| `ambiguous_upper_body_colour` | 272 | 455 |
| frame_age 中央/最大 | 14.2 / 1432.9 ms | 13.6 / 960.3 ms |

- ベンチは`ambiguous_front_cones`が25%（オレンジ機材・背景の黄色コーンがROIに入っていた時間帯）。
- フィールドは`no_candidate`が14%（コーンがROI外・視野外の時間帯）。
- 距離が確定したときのrangeは0.65〜1.03 m（ベンチ）。フィールドでは3.87 mまで観測。

### 4.2 intentログ（measured、`cone_intent_live_r01`・`_r02`）

`cone_ffb_intent_summary.json`とJSONLの集計（[CSV](cone_intent_summary_20261216.csv)）。

| 項目 | ベンチ r01 | フィールド r02 |
|---|---:|---:|
| records | 30107 | 62274 |
| queue drops | 0 | 0 |
| confirmed | 2784 | 316 |
| intent direction -1 / 0 / +1 | 1430 / 27323 / 1354 | 76 / 61958 / 240 |
| publish calls / failures | 36208 / **0** | 65485 / **0** |
| hold記録数（summaryのhold_publishes） | 534（556） | 132（145） |
| 公開WARNING -1 / +1 | 1022 / 1484 | 132 / 316 |
| 公開CRITICAL -1 / +1 | 803 / 9 | 0 / 0 |
| publish-active区間 | 23（合計139.80秒、最長18.08秒） | 9（合計18.76秒、最長3.44秒） |
| dry_run / published_to_ros | false / true | false / true |

- ベンチのpublish calls 36208はstatusログのブロック数36208と一致。
- フィールドr02のpublish-active 9区間（r02開始=17:35:29頃）:
  - 17:36:11 右2.48秒、17:36:21 右3.44秒（中央再確認前の右警告）
  - 17:54:48 右2.44秒、17:55:22 右2.40秒、17:55:43 左1.48秒、17:55:55 左0.48秒、17:56:36 左1.92秒（17:55の走行。statusログ欠落を補完）
  - 18:15:04 左1.80秒、18:15:32 右2.32秒（statusログと一致）
- 17:49の`ambiguous_front_cones`の走行ではpublish-activeなし。
- ホールド: ベンチ534記録・フィールド132記録（summaryの`hold_publishes`は556・145）。

## 5. 分かったこと（運用）

1. **ROI内は候補1本だけ**。背景の黄色コーンやオレンジ機材が入ると`ambiguous_front_cones`で距離が保留され、無出力になる。
2. 人がコーンを持って動かすと`colour_contour_reaches_roi_edge`や`insufficient_upper_body_colour_evidence`で保留。
3. **adapterを再起動するとstatusの`ros2 topic echo`が止まる**。再起動後にstatusを再実行する。フィールドは別ログに。
4. 中央は見た目の画面中央ではなく**青い経路の中心線**。`dir=+0`で無出力。
5. UIの`pub=`は要求値。CRITICALの0.40はadapterの上限で0.25になる（ベンチのlogで確認）。
6. 受信UIは映像送信より先に起動（12/14のメモどおり）。

## 6. 未解決・次回

- 低速度の距離閾値: 2.0 mはTTC>4 sでPATH。0.3 m/sではCRITICALが0.6 m付近。今日のフィールドはWARNINGのみ。
- 強度の段階化: WARNING/CRITICALともapplied 0.25。
- 横位置校正点の追加。
- `challenge_max_age_sec`は実機configが0.06（設計0.1）。
- （完了）受信UIのintentログ（`cone_intent_live_r01`・`_r02`）とmotionログ（`cone_motion_live_r01`・`_r02`）を回収・集計（§4.1・§4.2）。
- 青箱の通過課題＋Δyawの予備3名。

## 7. 成果物

- [代表資料](report_assets/README.md)
- [status集計](cone_ffb_status_summary_20261216.csv)・[セグメント](cone_ffb_segments_20261216.csv)
- [解析スクリプト](summarize_cone_status.py)
- [起動手順・注意](../2026-12-14/CONE_FFB_RUNBOOK.md)
