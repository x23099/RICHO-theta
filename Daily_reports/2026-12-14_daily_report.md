# 2026-12-14 日報：青箱N/M/Bパイロット・B方式の成立・コーンFFB publish経路の実装

## 1. 到達点

1. **B（0.25、continuous、2000ms+1.5s、clear_frames 15）が実機で成立**。2区間1.33秒/1.84秒の連続、`direction`は箱左-1/右+1、fault 0、不快感1。
2. **M（現行フィールドのtriple 0.05）も不快ではない**。20 frame・6バーストの弱い警報。連続M（0.05 continuous）は「ひたすら細かい振動」で不快、現行tripleとは別物と確認。
3. **主観（1名）**: 距離感の把握性はN 1 / M 2 / B 5。不快感はすべて1。Bが最良。
4. **計測指標の問題を特定**。接近そのものが箱側への旋回で、絶対値版の危険方向操作率は6/6。**Δyaw（警告前0.5秒→後0.5秒）**と**通過課題**に設計を修正。
5. **強度が危険度を伝えていない**。WARNING 0.25 / CRITICAL 0.40の要求が上限0.25にクランプされ、両方0.25で一定。
6. **コーンFFBのpublish経路を実装**（`cone_ffb_publish_bridge`）。確定intentのみ、0.5秒ホールド、0.5秒staleでCLEAR、24Hz再publish。sourceは`cone`でrelay/adapterを揃える。テスト2360件OK（skip 6）。
7. **実機起動手順とエラー対処をrunbook化**。受信UIは映像送信より先、repoは`~/yopi_ws/RICHO-theta`、adapterは更新後に再起動して`expected_source=cone`を確認。
8. **コーンが用意できず、publish経路の実機確認は次回**。受信UIの起動・映像表示・`no_candidate`まで確認。

## 2. 作業条件・Git状態

- 作業日は2026-12-14。学校でカメラ・Kobuki・G923を使用。
- カメラPC：`matunuc-NUC13ANHi5:~/theta_ws`。青箱パイロットは`run_field_experiment.py`（relay込み）。
- ハンコンPC：`hsr-Alienware-m16-R2`。リポジトリは**`~/yopi_ws/RICHO-theta`**（`~/theta_ws`は無い）。G923、adapter、受信UI、relayは同じPC。
- ROS_DOMAIN_ID 88。0.25はフィールド承認済み、通常運用は0.05。
- 生データは`~/Downloads`（tar 3本、status log 6本）、Git管理外。代表資料はCSV 3点を`report_assets/`へ保存。
- 本日commit（RICHO-theta）: `29465ea`、`8241152`、`543b17c`、`a2fc8cc`、`1812893`、`83ed5ee`、`85060c9`。
- 本日commit（FFB_feedback_control）: `f3e09a7`、`eea6186`、`e934ff6`。

## 3. 実施内容

### 3.1 0.5秒ホールドのcadence修正とM条件の再定義

- 12/11のhold05 configが`collision_ffb_cadence=triple`のままだったため、`continuous`へ修正（`29465ea`）。
- r01（15:18、bench、triple）は10区間・最長0.15秒で「がががっ」となり、赤の後は無抵抗。
- r02（15:31、bench、continuous）は**5区間・最長4.48秒**。警告中は連続した強い抵抗。faultはwatchdog 1のみ。
- M continuous 0.05（15:47）は700 frame・2区間（22.22秒/2.67秒）の連続振動で**不快**。現行フィールドMはtriple 0.05（20バースト）で、弱いが不快ではない（16:00に確認）。
- これを受け、設計のM条件を**現行フィールドM（triple、0.05、120ms、clear_frames 3）**へ修正（`8241152`、`543b17c`）。

### 3.2 青箱N/M/Bパイロット r01（被験者1名・方法検証）

- 16:45〜17:00、接地フィールド、N→M→B、各2試行（左1・右1）。
- 条件:

| 条件 | cadence | clear_frames | direction_enabled | adapter |
|---|---|---|---|---|
| N | continuous | 15 | 1 | **なし**（`ffset -a 15`のみ） |
| M | triple | 3 | 0 | `MAG=0.05 DURATION=120 BENCH=false` |
| B | continuous | 15 | 1（`side_direction`） | `MAG=0.25 DURATION=2000 BENCH=false` |

- 3条件とも`collision_ffb_challenge_max_age_sec=0.06`（設計値0.1とは不一致）。
- 箱は左右0.13〜0.19 m、警告z 1.0〜1.2 m、最初のCRITICALで停止。

### 3.3 コーンFFBのpublish経路

- `src/cone_ffb_publish_bridge.py`を追加。確定（3連続一致）かつ方向ありのWARNING/CRITICALだけ力を出し、消えた後0.5秒保持、新しいmotion結果が0.5秒来なければCLEAR。
- 受信UIに`--cone-ffb-publish`、`--cone-ffb-source cone`。`rclpy.init()`後に`CollisionFfbPublisherBridge`（`source=cone`、`freshness_mode=clock`）を作り、ブリッジを接続。終了時にCLEAR。
- JSONLに`published_risk_level`/`published_direction`/`publish_success`/`publish_error`/`hold_active`、summaryに`publish_calls`/`publish_failures`を追加。
- `start_adapter.sh`に`SOURCE`（既定`bird_eye`）を追加。relayとadapterの`expected_source`を`cone`に揃える。
- テスト: 新規10件を含む2360件OK（skip 6）。

### 3.4 実機起動メモ

- [CONE_FFB_RUNBOOK.md](../Experimental_results/2026-12-14/CONE_FFB_RUNBOOK.md)を作成。起動順、パス、当日のエラー9件と対処を記録。
- 特記: 受信UIは映像送信より先に起動する（後だと映像が遅れる）。statusはadapterの後（先だとトピック型が不明で失敗）。旧adapterが残るとG923のwriter lockで起動できない。別ホストのrelayは`ps`に出ない。

## 4. 定量結果

### 4.1 FFB status（measured）

`/collision/ffb_status`の集計（`report_assets/ffb_status_summary_20261214.csv`）。

| run | 条件 | 時間 | active | applied | direction | 区間 | 最長 | fault |
|---|---|---:|---:|---:|---|---:|---:|---:|
| B_hold_r01 | bench、triple | 34.1 s | 31 | 0.25 | +1 | 10 | 0.15 s | 0 |
| B_hold_r02 | bench、continuous | 45.4 s | 397 | 0.25 | +1 | 5 | **4.48 s** | 1（watchdog） |
| M_continuous_005 | bench、continuous 0.05 | 39.3 s | 700 | 0.05 | 0 | 2 | 22.22 s | 1（watchdog） |
| M_field_triple | bench、triple 0.05 | 41.6 s | 65 | 0.05 | 0 | 20 | 0.13 s | 0 |
| **Pilot_M** | field、triple 0.05 | 132.3 s | 20 | 0.05 | 0 | 6 | 0.18 s | 0 |
| **Pilot_B** | field、continuous 0.25 | 78.5 s | 89 | 0.25 | **-1 / +1** | 2 | **1.84 s** | 0 |

- Pilot_Bの`direction`は箱左-1/右+1で一致。fault 0。
- Pilot_Bはcorridor外でもactiveなframeが31（0.5秒ホールドが短い落ちを橋渡し）。
- Nはadapterなしで物理力0。`detections.csv`の`collision_ffb_active`はintentであり、物理力ではない。

### 4.2 パイロットの幾何（measured）

`report_assets/pilot_r01_trials.csv`。

| 条件 | 側 | 警告z | 停止z | 警告→停止 | x@警告 | TTC最小 | 警告継続 |
|---|---|---:|---:|---:|---:|---:|---:|
| N | R | 1.07 | 0.79 | 1.68 s | +0.167 | 1.96 s | 1.92 s |
| N | L | 1.08 | 0.84 | 1.17 s | -0.178 | 1.46 s | 1.47 s |
| M | R | 1.02 | 0.79 | 1.37 s | +0.129 | 1.77 s | 1.20 s |
| M | L | 1.06 | 0.82 | 1.19 s | -0.186 | 1.44 s | 1.03 s |
| B | L | 1.01 | 0.84 | 1.37 s | -0.169 | 1.63 s | 1.33 s |
| B | R | 1.18 | 0.78 | 1.46 s | +0.185 | 1.42 s | 1.84 s |

- 幾何は条件間でほぼ同じ。プロトコルの配置は再現できている。

### 4.3 主観（1名、measured）

`report_assets/pilot_r01_ratings.csv`。尺度は不快感1=全く不快でない〜5、距離感1=分からない〜5。

| 条件 | 不快感 | 距離感 | コメント |
|---|---:|---:|---|
| N | 1 | 1 | 何も返らない |
| M | 1 | 2 | 3連パルスが弱い |
| B | 1 | 5 | 申し分ない |

### 4.4 危険方向操作（measured、ただしタスク依存）

- 警告前後0.5秒のヨー角速度は、全6試行で警告前から箱の側を向いていた（例: 箱左で+0.32 rad/s）。
- 絶対値版「箱側を向いたか」は**6/6**。条件間を判別できない。
- Δyaw（後−前）は −0.014〜+0.042 rad/s でほぼ中立。

## 5. 判断

1. **B方式（0.25、continuous、2000ms+1.5s、0.5秒ホールド、side_direction）を採用**。実機の連続性・左右・fault・主観が成立。
2. **Mは現行フィールドのtriple 0.05**。continuous Mは採用しない。
3. **主要比較はN vs B**、副次はM vs B（現行警報 vs 提案）。MとBは効果種類・cadence・durationが違うため、方向だけの分離ではないと明記済み。
4. **主要指標をΔyawに変更**し、課題を「箱へ向かう」から「レーン維持して通過」へ変える。
5. **強度の段階化は次回**。現状はWARNING/CRITICALとも0.25で、距離・危険度を強度で伝えていない。「距離感5」は提示の有無と左右の確信によるものと考える（inferred）。
6. **コーンは実装まで**。実機確認はコーン入手後。

## 6. 未解決・次回

1. **コーンFFBベンチ**: runbook §3.7（`--cone-ffb-publish`、`_r02`ディレクトリ、0.25、車輪浮かせ）。`published_direction`・`publish_success`・`applied`・`fault`を確認。
2. **低速度の距離閾値**: 2.0 mはTTC>4 sでPATH。距離ベースのWARNING/CRITICALを設計で決める（場当たり変更はしない）。
3. **強度の段階化**: 上限0.25内でWARNING/CRITICALを分ける。
4. **横位置校正点の追加**: ±0.15/±0.35、1.2/1.8 m。2〜3 cmでリスク段階が変わる。
5. **`challenge_max_age_sec`**: 実機configは0.06、設計は0.1。本実験前に揃える。
6. **青箱プロトコル**: 通過課題＋Δyawで予備3名（NASA-TLX、不快感、選好）。
7. カメラPCのunit test 1件（未解決）。

## 7. 成果物

- [実験メモ](../Experimental_results/2026-12-14/README.md)
- [コーンFFB実機起動メモ](../Experimental_results/2026-12-14/CONE_FFB_RUNBOOK.md)
- [パイロット解析スクリプト](../Experimental_results/2026-12-14/summarize_pilot.py)
- [代表資料](../Experimental_results/2026-12-14/report_assets/README.md)（試行CSV、評定CSV、status集計CSV）
- [本実験設計](../Experimental_results/2026-12-11/EXPERIMENT_DESIGN.md)（Δyaw・通過課題を反映）
- 代表画像は置いていない。生映像はGit管理外、受信UIの画面はファイル未保存のため（[report_assets/README.md](../Experimental_results/2026-12-14/report_assets/README.md)）。
