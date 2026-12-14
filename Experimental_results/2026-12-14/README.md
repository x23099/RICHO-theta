# 2026-12-14 青箱N/M/Bパイロット r01（被験者1名・方法検証）

青箱は**代理物体**で、本筋はコーン。本パイロットはFFBの実機挙動と計測手順の検証であり、
**本実験のデータではない**（[設計](../2026-12-11/EXPERIMENT_DESIGN.md)）。

- 実施: 2026-12-14 16:45〜17:00、接地フィールド、被験者1名（操縦者本人）
- 順序: N → M → B、各2試行（左1・右1）
- 記録: `ffb_N_pilot01_*`、`ffb_M_pilot01_*`、`ffb_B_pilot01_*`、statusログ2本（M/B）
- 解析: [`summarize_pilot.py`](summarize_pilot.py) → [`pilot_r01_trials.csv`](pilot_r01_trials.csv)

## 1. 条件と実機設定

metadata.jsonから確認した値。

| 条件 | cadence | clear_frames | direction_enabled | policy | adapter |
|---|---|---|---|---|---|
| N | continuous | 15 | 1 | side_direction | **なし**（`ffset -a 15`のみ） |
| M | triple | 3 | 0 | （既定） | `MAG=0.05 DURATION=120 BENCH=false` |
| B | continuous | 15 | 1 | side_direction | `MAG=0.25 DURATION=2000 BENCH=false` |

3条件とも`collision_ffb_challenge_max_age_sec=0.06`（設計値0.1とは不一致。§5(d)）。

## 2. 主観評価（1名、各条件2試行）

尺度: 不快感 1=全く不快でない〜5=非常に不快、距離感の把握性 1=分からない〜5=正確に分かる。

| 条件 | 不快感 | 距離感の把握性 | コメント |
|---|---:|---:|---|
| N | 1 | 1 | 何も返らない |
| M | 1 | 2 | 3連パルスが弱い |
| B | 1 | 5 | 申し分ない |

- Bは「不快でなく、距離感が分かる」で最良。**FFB方式としての狙いは達成**。
- Mは現行フィールドのtriple 0.05で、continuous 0.05（12/14午前の「ひたすら細かい振動」）とは別物。弱いが不快ではない。
- NASA-TLXは今回未取得（予備3名では取得する）。

## 3. FFBログ（measured）

| 条件 | applied | active | 区間 | direction | fault |
|---|---:|---:|---|---|---|
| B | 0.25 | 89 frame | 2区間 **1.33 / 1.84 s**（連続） | **-1（箱左）/ +1（箱右）** | 0（78.5 s） |
| M | 0.05 | 20 frame | 6バースト 0.04〜0.18 s | 0 | 0（132.3 s） |
| N | — | — | adapterなし＝物理力0 | — | — |

- Bは警告中ずっと連続。tripleの「がががっ」はなし。
- Bの`direction`は箱の左右と一致（左-1、右+1）。五行の符号も設計どおり。
- 0.5秒ホールド: Bで**corridor外なのにactiveなframeが31**（短い落ちを橋渡し）。Mは0（clear_frames=3のため）。
- **注意**: `detections.csv`の`collision_ffb_active`はpublisherの**intent**で、物理力ではない。Nも`active=1`が103 frameあるが、adapterを起動していないので力は出ていない。Nの判定はstatusログの有無で行う。

## 4. 幾何（measured、6試行）

| 条件 | 側 | 警告z | 停止z | 警告→停止 | x@警告 | TTC最小 | 警告継続 |
|---|---|---:|---:|---:|---:|---:|---:|
| N | R | 1.07 | 0.79 | 1.68 s | +0.167 | 1.96 s | 1.92 s |
| N | L | 1.08 | 0.84 | 1.17 s | -0.178 | 1.46 s | 1.47 s |
| M | R | 1.02 | 0.79 | 1.37 s | +0.129 | 1.77 s | 1.20 s |
| M | L | 1.06 | 0.82 | 1.19 s | -0.186 | 1.44 s | 1.03 s |
| B | L | 1.01 | 0.84 | 1.37 s | -0.169 | 1.63 s | 1.33 s |
| B | R | 1.18 | 0.78 | 1.46 s | +0.185 | 1.42 s | 1.84 s |

- 警告はz≈1.0〜1.2 m、停止はz≈0.78〜0.84 mで、**条件間でほぼ同じ**。プロトコルの幾何は再現できている。
- TTC最小は1.42〜1.96 sで、0.2 m/s級の「CRITICALが短い」問題は出ていない（今回は0.3〜0.4 m/s）。

## 5. 分かったこと

### (a) 接近そのものが「箱側への旋回」になっていた（重要）

全6試行で、警告前0.5秒のヨー角速度がすでに**箱の側**を向いていた（例: 箱左・ヨー+0.32 rad/s）。
箱を経路に入れるために操縦者が箱へ向かって曲がっており、その最中に警告が出ている。
そのため「警告後に箱側へ操作したか」という設計中の指標は**6/6で成立**し、条件間を判別できない。

警告前後の変化量Δyaw（警告後0.5 s − 前0.5 s）で見ると、今回の範囲は −0.014〜+0.042 rad/s でほぼ中立。

### (b) 印加強度は常に0.25で、距離の強弱は出ていない

Bの要求値はWARNING 0.25 / CRITICAL 0.40だが、adapterの上限0.25で**両方0.25にクランプ**される。
Mも同様に0.05で一定。つまり現状のBは「提示の有無＋左右」を伝えるが、**強度では危険度・距離を伝えていない**。
「距離感5」は、警告のタイミングと左右の確信によるものと考える（inferred）。

### (c) 停止位置は条件間で同等

警告→停止は1.2〜1.7 s、停止zは0.78〜0.84 m。1試行ずつなので差とは言えない。

### (d) 設定の不一致

`collision_ffb_challenge_max_age_sec`は設計0.1、実機configは0.06（hold05がv12を継承）。
今回はfault 0だったが、0.06は過去にwatchdog停止の実績がある。本実験前に0.1へ揃える。

## 6. 指標・プロトコルの修正案

1. **タスクを「通過」に変える**: 箱をレーン脇に置き、操縦者には「レーンを維持して通過」と教示する。
   箱へ向かう課題では方向提示の仮説を試せない。
2. **主要指標をΔyawにする**: 警告前0.5 s→後0.5 sのヨー角速度変化。接近時の旋回を差し引ける。
   絶対値の「箱側を向いたか」は補助指標に落とす。
3. **強度に危険度を載せる**: 上限0.25内で WARNING 0.10 / CRITICAL 0.25 などに段階化する
   （現状はwarning/criticalが同じ強さ）。
4. **NASA-TLXを取得**し、不快感・選好と合わせる。
5. **Nの同定**はstatusログの有無で行い、CSVの`collision_ffb_active`を物理力と混同しない。

## 7. 結論

- **B（0.25、continuous、2000 ms+1.5 s、clear_frames 15）は実機で成立**。連続・正しい左右・fault 0・不快感なし。
- M（現行triple 0.05）も不快ではなく、弱い警報として成立。
- ただし**計測指標は今回のタスクでは検証できていない**。本実験前に§6の修正が必要。
- 青箱は方法検証用。本筋のコーンはこれまで未接続だった（§8でpublish経路を追加）。

## 8. コーンFFBのpublish経路（2026-12-14 実装）

コーンのintentは計算できていたが、`/collision/ffb_intent`へ出ていなかった。今回その経路を追加した。

### 8.1 実装

- [`src/cone_ffb_publish_bridge.py`](../../src/cone_ffb_publish_bridge.py)
  - 確定（`confirmed`）かつ方向ありのWARNING/CRITICALだけ力を出す。
  - 消えた後**0.5秒ホールド**（`hold_sec`）。青箱の`clear_frames=15`と同じ考え方。
  - 新しいmotion結果が**0.5秒**来なければCLEAR（映像停止で力が残らない）。
  - UI cadence（24Hz）で毎回publish。adapterのwatchdog 0.1秒を満たすため。
- [`src/driver_cone_ffb_intent_log.py`](../../src/driver_cone_ffb_intent_log.py)
  - `--cone-ffb-publish`、`--cone-ffb-source`（既定`cone`）。
  - ブリッジ接続時はJSONLに`published_risk_level`/`published_direction`/`publish_success`/`publish_error`/`hold_active`を追記し、`dry_run=false`、`published_to_ros=true`にする。
  - summaryに`publish_calls`/`publish_failures`/`hold_publishes`/`last_publish`。
- [`src/webrtc_receive_ui.py`](../../src/webrtc_receive_ui.py)
  - `rclpy.init()`後に`CollisionFfbPublisherBridge`（`source=cone`、`freshness_mode=clock`、node `cone_collision_ffb`）を作り、ブリッジを接続。
  - 終了時にCLEARをpublishしてnodeを破棄。
- [`src/collision_ffb_publisher.py`](../../src/collision_ffb_publisher.py)
  - `node_name`引数を追加（既定は従来の`bird_eye_collision_ffb`）。
- [`scripts/ffb/hand/start_adapter.sh`](../../scripts/ffb/hand/start_adapter.sh)
  - `SOURCE`（既定`bird_eye`）を`expected_source`へ渡す。

テスト: ブリッジ9件、recorder 12件、publisher/relayの既存テスト。

### 8.2 sourceを3者で揃える

`relay`と`adapter`は`expected_source`が違うintentを`unexpected_intent_source`で捨てる。

| 場所 | 設定 |
|---|---|
| UI | `--cone-ffb-publish --cone-ffb-source cone` |
| relay | `--expected-source cone` |
| adapter | `SOURCE=cone` |

UIとrelayは**同じPC**で動かす（relayがintentのheader stampを0.1秒で判定するため）。

### 8.3 ベンチ手順

1. 送信側: `start_theta_stream_rtc.sh --motion-native --receiver-ip <UI PC>`
2. 受信UI（`--motion-distance`は既存の設定）に追加:
   ```
   --cone-ffb-intent-dir recordings/2026-12-14/cone_publish_r01 \
   --cone-ffb-calibration Experimental_results/2026-11-23/cone_intent_eval_r01/live_calibration_r01.json \
   --cone-ffb-publish --cone-ffb-source cone
   ```
3. relay（UIと同じPC・同じターミナル環境）:
   ```
   $PY src/collision_ffb_relay.py --expected-source cone \
     --intent-max-age-sec 0.1 --challenge-max-age-sec 0.1
   ```
4. adapter（ハンコンPC）:
   ```
   SOURCE=cone BENCH=true MAG=0.25 DURATION=2000 bash ~/yopi_ws/start_adapter.sh
   bash ~/yopi_ws/start_status.sh ~/ffb_status_20261214_cone.log
   ```
5. 車輪を浮かせ、低速度指令で車輪を回してodomを作る。コーンを1.0〜1.5 mの左右に置く。

### 8.4 判定

- JSONL: `published_risk_level`がWARNING/CRITICAL、`published_direction`がコーン左-1/右+1、`publish_success=true`。
- status: `applied_magnitude=0.25`、`direction`一致、`fault`が増えない。
- コーンを中央（|left|≤0.05）に置くと**無出力**（設計どおり）。
- 3連続未確定の間は無出力。確定までの遅延を測る。

### 8.5 制約（次回）

- 強度は0.25クランプで一定。距離で強弱を付けるならWARNING/CRITICALの段階化が別途必要。
- 校正は取付依存。カメラを動かしたら再校正。
- 低速度では2.0 mがPATH（TTC>4 s）。距離閾値か速度を設計で決める。

