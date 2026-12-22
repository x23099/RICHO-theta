# 2026-12-22 V条件（振動のみ）の強度ラダー

V（振動型）の実機振幅を決めるベンチ。Rと同じ確定アラートを direction 0・continuous で出力し、
adapterの`MAG`を 0.05 → 0.25 に変えて、気づきやすさと不快感を評定した。

- 実施: 2026-12-22 15:50〜16:00（学校、ベンチ・車輪浮かせ）
- ハンコンPC `hsr`、`~/yopi_ws/RICHO-theta`（HEAD `e8eb2ff`、コード`6423791`）
- 設定: adapter `SOURCE=cone BENCH=true DURATION=120 MAG=<ラダー>`、relay `--expected-source cone --intent-max-age-sec 0.1 --challenge-max-age-sec 0.1`、UI `--cone-ffb-mode vibration`（`recordings/2026-12-22/..._r02`）
- 校正: `Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json`

## 1. 午前の不調（r01、不使用）

- PC再起動後に走行すると、前進・後退に関わらず一定の円弧（odom `w/v=7.59 rad/m`、半径約0.13 m）で曲がった。
- `/handle/steering_angle_deg=0`、`/cmd_vel_joy`は`angular.z=0`（前進時も）→ **指令はまっすぐ**。
- 前進時のodom `v`は指令0.15の約半分。**左車輪が駆動していない**パターンと一致。
- その後「なんかわからんけど治った」とのことで再開。原因は未確定（車輪の挟まり・接続・バッテリー等）。r01のログは不使用。

## 2. ラダーの結果（measured）

### 2.1 振動の出方（intent r02・status m005/m010）

- intent r02: 11708 records（509.7秒）、confirmed 1649、**published_active 1814（全部 direction 0）**、WARNING 119／CRITICAL 1695、publish失敗 0、hold 171、active 8区間（合計77.0秒、最長30.1秒）
- status m005（7618ブロック、15:50:55〜15:56:00）: active 753 frame、**applied 0.05**、requested 0.25/0.40、**direction 0**、ttc_critical 735／ttc_warning 18、**fault 0**、**1区間 30.07秒の連続**
- status m010（1290ブロック、15:56:24〜15:57:15）: active 558 frame、**applied 0.10**、direction 0、**fault 0**、2区間（17.40 / 4.84秒）
- → tripleの「3発で止まる」は解消。**警告中ずっと連続振動**（continuous）を確認。
- 0.15 / 0.20 / 0.25のstatusログは未回収（評定のみ）。

### 2.2 評定（1名・非盲検）

[CSV](cone_vibration_ladder_ratings_20261222.csv)

| MAG | 気づきやすさ 1–5 | 不快感 1–5 | コメント |
|---|---:|---:|---|
| 0.05 | 1 | 2 | 弱い、気づかない |
| 0.10 | 1 | 1 | まだ弱い |
| 0.15 | 2 | 1 | 気づけるけどちょっと弱い |
| **0.20** | **4** | **2** | **いい感じ。不快感というか危険だと感じられそうな振動** |
| 0.25 | 5 | 3 | ちょっと強い。でも人によってはこっちのほうがいいかも |

## 3. 決定（仮）

- **V条件のMAG = 0.20**（第一候補）。R（0.25の定常抵抗）と比べて気づきが十分で、不快感は2。
- 0.25は代替（「ちょっと強い」、被験者によっては好む可能性）。1名の非盲検評定なので、予備で再確認する。
- 0.05〜0.15は弱く、V条件には不足。

## 4. 次

- 残りの未確定事項: 課題のアンカー（警告 or 幾何1.0 m）、主要指標（Δyaw 1.0/2.0秒 or 二値）、停止条件。
- その後、N/V/Rの3条件で素な被験者1名の予備。

## 5. 成果物

- [評定CSV](cone_vibration_ladder_ratings_20261222.csv)
- [intent集計](cone_intent_summary_20261222.csv)
- [status集計](cone_ffb_status_summary_20261222.csv)・[セグメント](cone_ffb_segments_20261222.csv)

## 6. 予備・幾何確認の手順書と評定フォーム（同日・追記）

- 手順書: [pilot/PILOT_RUNBOOK.md](pilot/PILOT_RUNBOOK.md)（幾何パイロット→素な被験者1名のN/V/R予備、条件ごとのコマンド、安全チェック、回収）
- 評定: [pilot/forms/](pilot/forms/)（NASA-TLX Raw TLX、気づき・距離感・不快感1〜5、選好、試行ノート、条件順6パターン、CSVテンプレート）

## 7. 解析スクリプト（同日・追記）

- [pilot/analysis/README.md](pilot/analysis/README.md): 予備・本実験用のオフライン解析3本（制御・FFBには触れない）。
  - `analyze_approaches.py`: intent JSONLからアプローチ抽出（TTC 4秒アンカー）、Δyaw_away（1.0 s主、0.5/2.0 s感度）、
    回避開始時間、即時回避率、危険方向操作率、`|left_m|`最小、警告/确认/publish有無。
  - `lane_deviation.py`: odom pose CSVからL字レーン中心線に対する横ずれ・境界超過（車体端）・逸脱0/1。手押し戻しは周回に数えない。
  - `summarize_ratings.py`: NASA-TLX・気づき・距離感・不快感の条件別記述統計、N−R/N−V/R−Vの対応Wilcoxon（Holm）、選好集計。
- テスト: `tests/test_pilot_analysis.py`（29件）。全テスト2399件OK（skip 6）。

## 8. 実験計画書（申請用）・説明文/同意書（案）（同日・追記）

- [experiment_plan/README.md](experiment_plan/README.md):
  - `EXPERIMENT_PLAN_JA.pdf`（A4・最小構成）: 実験計画書本体（要旨、条件N/V/R、L字コースと図、手順、評価項目、予定スケジュール、期待される結果・意義・限界、参考文献）。背景・仮説、参加者、装置、主要指標の定義、解析方法、安全・倫理の節は依頼により削除（設計書・同意書に記載）
  - `CONSENT_FORM_JA.pdf`（A4・3ページ）: 別紙1 実験参加のご案内と同意書（案）
  - `course_layout.png` / `make_course_layout.py`: L字コース上面図と生成スクリプト
  - Markdown原稿（`EXPERIMENT_PLAN_JA.md`, `CONSENT_FORM_JA.md`）と印刷CSS（`plan_print.css`）
  - 提出前に埋める項目（【 】）と確定・確認事項（V強度、実寸法、旋回方向、直接視認、倫理審査様式）はREADMEに記載。

