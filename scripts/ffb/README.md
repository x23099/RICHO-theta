# FFB 固定スクリプト（ハンコンPC / カメラPC）

毎回の`source`忘れ、`G923_EVENT`の空、`ros2 launch`のパス誤りをなくすための固定手順。
スクリプトは各PCのホームに置いて使う。

## ハンコンPC（hsr）: `~/yopi_ws/`

受信UI・relay・adapter・G923は同じPC。リポジトリは**`~/yopi_ws/RICHO-theta`**（`~/theta_ws`は無い）。コーンFFBの起動順とエラー対処は[CONE_FFB_RUNBOOK.md](../../Experimental_results/2026-12-14/CONE_FFB_RUNBOOK.md)。

### 初回だけ

```bash
cd ~/yopi_ws
# このリポジトリの scripts/ffb/hand/*.sh をコピーするか、READMEのbase64で作成
chmod +x ~/yopi_ws/*.sh
```

### いつもの起動

**ターミナル1（駆動）**:

```bash
bash ~/yopi_ws/start_drive.sh
```

`kobuki_launch_no_ffb_follow.py`をパス指定で起動する。sourceと`G923_EVENT`はスクリプト内で処理。

**ターミナル2（adapter、ベンチ0.25）**:

```bash
BENCH=true MAG=0.25 DURATION=5000 bash ~/yopi_ws/start_adapter.sh
```

**フィールド（0.25、2000ms）**:

```bash
BENCH=false MAG=0.25 DURATION=2000 bash ~/yopi_ws/start_adapter.sh
```

**ターミナル3（statusログ）**:

```bash
bash ~/yopi_ws/start_status.sh
# または出力先を指定
bash ~/yopi_ws/start_status.sh ~/ffb_status_20261208_field.log
```

### 単体で環境確認

```bash
source ~/yopi_ws/env_ffb.sh
```

`G923_EVENT`、`oit`、`twist_mux`の解決を表示する。失敗時はG923のby-id一覧を出す。

## カメラPC（matunuc）: `~/theta_ws/`

### 初回だけ

```bash
cd ~/theta_ws
# scripts/ffb/camera/*.sh をコピーするか、READMEのbase64で作成
chmod +x ~/theta_ws/*.sh
```

### いつもの起動

```bash
source ~/theta_ws/env_camera.sh
ROOT=recordings/2026-12-08/field_safety_r01 LABEL=ffb_B_field_safety_r01 bash ~/theta_ws/run_bird_eye.sh
```

`ROOT`は新規ディレクトリにする。既存なら`_r02`などに変える。
unit testsの1件が未解決のため`--skip-tests`を内包している。

### 環境確認

```bash
source ~/theta_ws/env_camera.sh
```

`RUN_PY`、`CFG`、`oit_interfaces`のimportを確認する。

## パラメータ

| 変数 | 既定 | 意味 |
|---|---|---|
| `MAG` | 0.25 | `max_magnitude`。ベンチ/フィールドの強度 |
| `DURATION` | 5000 | `effect_duration_ms`。ベンチ5000、フィールド2000 |
| `BENCH` | true | `bench_mode`。フィールドはfalse |
| `AUTOCENTER` | 15 | デバイスautocenter |
| `SIGN` | 1.0 | `constant_direction_sign`（+1でbox左→右引き） |
| `SOURCE` | bird_eye | `expected_source`。コーンFFBでは`cone`（relayも同じ値にする） |
| `ROOT` | 2026-12-08/field_safety_r01 | カメラの記録先 |
| `LABEL` | ffb_B_field_safety_r01 | 実験ラベル |

## 安全

- ベンチは車輪を浮かせる。フィールドは低速・広い場所・安全確認者・e-stop。
- フィールドの通常上限は0.05。`MAG=0.25`は安全レビュー用の明示指定。
- `BENCH=true`のままフィールドを走らせない。
- 0.30以上は計画書の絶対上限を超えるため行わない。

## コーンFFB（publish、ベンチ）

UIの`--cone-ffb-publish`で、確定したコーンintentを`/collision/ffb_intent`へ出す。
`--cone-ffb-intent-dir`と`--cone-ffb-calibration`が必須。

- **sourceは3者で揃える**: UI `--cone-ffb-source cone`、relay `--expected-source cone`、adapter `SOURCE=cone`。不一致は`unexpected_intent_source`で捨てられる。
- **UIとrelayは同じPC**で動かす。intentのheader stampをrelayが`intent_max_age_sec 0.1`で判定するため。
- 3連続一致が未確定、または中央（|left|≤0.05）はCLEAR（方向なし）。
- 0.5秒ホールドはブリッジ側（`hold_sec=0.5`）。コーンは青箱の`warning_clear_frames`を使わない。
- 失敗時はUIのJSONLに`publish_error`、statusはadapter側で確認する。

## 注意

- `env_ffb.sh`/`env_camera.sh`は**source**する（`bash`で実行しない）。
- `start_*.sh`は実行する（`bash start_adapter.sh`）。
- `ffset`は失敗しても終了コード0のことがある。`env_ffb.sh`のG923存在チェックを先に通す。
