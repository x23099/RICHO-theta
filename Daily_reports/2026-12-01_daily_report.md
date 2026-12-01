# 2026-12-01 日報：G923定常力の`direction=0`を特定、backend修正後も無反応でlevel/再生経路が残課題

## 1. 到達点

1. **0.15/0.20の実機テストを実施**。`applied_magnitude`は0.15/0.20で正しく、`pattern=1`、`direction=-1`、`fault=false`。しかし**体感はなし**。
2. **0.20の初回は`0.1520`のタイプミス**で、実際は0.152。0.20はその時点では未実施だった。
3. **fftestの逆アセンブルで、定常力の`direction`フィールドが`0x4000`**と判明。backendは`0`だった。
4. **raw `FF_CONSTANT`で確認**。`direction=0x4000`なら0.15〜0.40でハンドルが回転。`direction=0`では0.8でも無反応。
5. **backendに`0x4000`を適用**。しかし実機はまだ無反応。
6. **autocenter 0、effect_duration_ms=5000、同一値の再upload抑制**を順に試すも無反応。
7. **Spring/Damperの特性を確認**。Springは`center`のみ有効、Damperは固定ドラッグ。定常力の代替にはならない。
8. **未解決**：backendのlevel変換（`FF_MAGNITUDE_MAX`）と、`_last_key`のstop時リセット。ここが次の確認点。

## 2. 作業条件・Git状態

- 作業日は2026-12-01。学校でカメラ・Kobuki・G923を使用。
- カメラPC：`matunuc-NUC13ANHi5:~/theta_ws`、`bird_eye`＋relay、B config（`side_direction`）、`continuous`。
- ハンコンPC：`hsr-Alienware-m16-R2:~/yopi_ws`、`collision_ffb_node` hardware、bench 0.15/0.20、`autocenter=15/0`。
- 駆動：`kobuki_launch_no_ffb_follow.py`。`handle`/`twist_mux`/`cmd_vel_mirror`。
- Git：前日commit`4386ffc`（1201v1、RUNBOOK/評定CSV）。本日分の日報・代表資料・HANDOFFをcommit/pushする。archiveは`~/Downloads`、Git管理外。

## 3. 実施内容

### 3.1 0.15/0.20（direction未修正）

- 0.15（15:45）：`applied=0.15`、active 121、`pattern=1`、`direction=-1`。体感なし。
- 0.20初回（15:47）：起動が`bench_max_magnitude:=0.1520`/`max_magnitude:=0.1520`。`applied=0.152`、active 112。**0.20は未実施**。
- 0.20 r02（16:25）：`constant_direction_sign=-1.0`、`applied=0.20`、active 108＋UNKNOWN pulse 3。体感なし。
- カメラ側は全runで`side_direction`、`continuous`、`direction=-1`、`path_in_collision_corridor=1`。

### 3.2 fftestとraw evdev

- fftest Constant（100%ゲイン）：ハンドルが**左へ自動回転**するほど強い。ただし右へ回すときの抵抗は小さい。
- fftest Damper：回す速さによらずほぼ同じ重さ。**センター戻りが遅くなる**。
- fftest Spring：センタリングが明確に速い。
- fftestの逆アセンブル：定常力の`direction=0x4000`。
- raw `FF_CONSTANT`（`const_test2.py`）：
  - `direction=0x4000`、0.4/0.8：左へ端まで回転。符号`-1`で右へ端まで。
  - `direction=0`、0.8：**動かない**。
  - `direction=0x4000`、0.15〜0.40、`±1`：すべて回転。

### 3.3 Spring/Damperの特性

- 中心をずらしたSpring：`center=8000`はほぼ初期位置へ戻る。`15000〜30000`は初期位置から約60°右で止まる。`30000`以上で重い方向が反転。
- 左右非対称Spring：`coeff_right`/`coeff_left`を3000〜30000に変えても差を感じない。
- Damper：固定ドラッグ。速度比例にはならない。
- 判断：Springで制御できるのは実質`center`のみ。Damperは「重さ」の連続制御に使えない。

### 3.4 backendの修正と再試験

- `collision_ffb_backend.build_constant_effect`のeffect directionを`0`→**`0x4000`**へ。
- `MAX_EFFECT_DURATION_MS`を`120`→**`5000`**（ベンチ用）。
- `apply`に`_last_key`/`_last_play`を追加。同じ(magnitude, pattern, direction)の間は再uploadせず、1秒ごとに再play。
- 19:59 constdir r01：`applied=0.15`、active 362。体感なし。
- 20:11 constdir r02：`autocenter=0`、`applied=0.15`、active 412。体感なし。
- 20:37 constdir r03：`effect_duration_ms=5000`、`applied=0.15`、active 507。体感なし。
- 20:50 constdir r04：再upload抑制、`applied=0.15`、active 543。体感なし。末尾に`fault=true`11件（`invalid_request:unknown_receiver_token`）。

### 3.5 環境・駆動

- `oit_interfaces`は`/home/matunuc/ffb/install`。sourceしないとpreflightが`No module named 'oit_interfaces'`でFAIL。
- preflightのunit testsは11/18 frame-packet成果物ガード6件でFAIL。`--skip-tests`で通した。
- `fftest`はマスターゲインを75%にし、autocenterを外すことがある。テスト後は`ffset -a`で戻す。
- `kobuki_launch_no_ffb_follow.py`で駆動。`ffb_follow`とのwriterロック競合を避ける。

## 4. 定量結果

### 4.1 実機run

| run | applied | pattern | direction | active | fault | 体感 |
|---|---:|---|---|---:|---:|---|
| 0.15 | 0.15 | 1 | -1 | 121 | 0 | なし |
| 0.152（タイプミス） | 0.152 | 1 | -1 | 112 | 0 | なし |
| 0.20 r02 | 0.20 | 1 | -1 | 108＋3 | 0 | なし |
| constdir r01 | 0.15 | 1 | -1 | 362 | 0 | なし |
| constdir r02（autocenter 0） | 0.15 | 1 | -1 | 412 | 0 | なし |
| constdir r03（duration 5000） | 0.15 | 1 | -1 | 507 | 1 | なし |
| constdir r04（replay抑制） | 0.15 | 1 | -1 | 543 | 11 | なし |

### 4.2 raw evdev

| fraction | sign | direction | 結果 |
|---:|---:|---|---|
| 0.4 | +1 | 0x4000 | 左へ端まで |
| 0.4 | -1 | 0x4000 | 右へ端まで |
| 0.8 | +1 | 0x4000 | 左へ端まで |
| 0.8 | +1 | 0 | **動かない** |
| 0.15〜0.40 | +1 | 0x4000 | すべて左へ回転 |
| 0.15〜0.30 | -1 | 0x4000 | すべて右へ回転 |

### 4.3 カメラ側

- 全runで`side_direction`、`continuous`、`collision_ffb_direction=-1`、corridor内。
- constdir r01：risk CRITICAL 334、active 362、corridor 361/621、box x median −0.215。
- constdir r02：CRITICAL 292、active 412、corridor 402/701、box x −0.219。
- constdir r03：CRITICAL 388、active 507、corridor 501/1098、box x −0.143。
- constdir r04：CRITICAL 449、active 543、corridor 544/1181、box x −0.145。

## 5. 判断

1. **G923の定常力は`direction=0`では出ない**。`0x4000`で出る。これはraw testとfftestの逆アセンブルで確定。
2. backendは`direction=0`だったため、0.15/0.20が無反応だったと**推定**される。ただし`0x4000`適用後も無反応なので、**それだけでは説明しきれない**。
3. raw testでは0.15が回転する。**大きさ0.15自体は知覚可能**。backendのlevel変換が小さい可能性がある。
4. `applied_magnitude`は正規化値で、実デバイスのint16 levelではない。statusだけでは実levelを確認できない。
5. `_last_key`を`_best_effort_stop_and_erase`だけでリセットしている。ノードの`stop`/`close`が別経路なら、2回目以降の再uploadがスキップされる可能性がある。
6. Spring/Damperは「重さ」の連続制御に使えない。Springは`center`のみ、Damperは固定ドラッグ。
7. フィールドの`max_magnitude=0.05`は不変。0.15/0.20はベンチ専用。

## 6. 未実施・課題

- **`FF_MAGNITUDE_MAX`/`ABSOLUTE_MAX_NORMALIZED_MAGNITUDE`の確認**：32767でなければlevelが桁違いに小さい。
- **`_last_key`のstop/close時リセット**：されていなければ、セグメント間で再uploadされない。
- **backend単体テスト**：ノード/カメラを通さず、`EvdevCollisionFfbBackend`で0.15を3秒出し、rawと同じか確認。
- **0.20の再試験**：levelと再生経路の確定後。
- **`unknown_receiver_token`**：constdir r04末尾の11件。カメラ側のコマンドが新adapterのtoken要件を満たしていない可能性。
- **unit tests**：11/18 frame-packet成果物ガード6件。skipTest化は未対応。
- **接地走行**：今回は車輪を浮かせた静的試験が中心。接地での知覚は未確認。

## 7. 次回（2026-12-02）

1. 次の5つを確認する。
   ```bash
   grep -n FF_MAGNITUDE_MAX ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
   grep -n ABSOLUTE_MAX_NORMALIZED ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
   grep -n "_last_key" ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
   grep -n "def stop" ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
   grep -n "def close" ~/yopi_ws/src/oit/oit/collision_ffb_backend.py
   ```
2. `FF_MAGNITUDE_MAX`が32767でなければ、level変換を修正。
3. `_last_key`がstop/closeでリセットされなければ、リセットを追加。
4. 32767なら、backendを単体で動かして0.15を3秒出し、rawと比較。
5. levelと再生経路が確定してから、0.20/0.25の再試験。0.5は最後。

## 8. 測定と推測の区別

**測定**

- 実機runの`applied_magnitude`/`pattern`/`direction`/`active`/`fault`（statusログ）。
- カメラ側のrisk/active/requested/direction/corridor/box x（detections.csv）。
- raw evdevの0.15〜0.40の回転、`direction=0`の無反応。
- fftestのConstant/Damper/Springの体感、Springのcenter依存、非対称coeffの無差。
- 0.1520のタイプミス（history）。

**推測・未確認**

- `direction=0`が無反応の主因という判断は、raw testとfftestからの推定。backendの`0x4000`適用後も無反応なので、追加要因が残る。
- `FF_MAGNITUDE_MAX`が小さいという仮説は未確認。
- `_last_key`のstop時リセット漏れは未確認。
- `unknown_receiver_token`の影響範囲は未確認（末尾のみ）。
- 0.20/0.25/0.30/0.5の体感は未確認。接地走行の知覚も未確認。
- 物理トルクは未測定。1被験者・非盲検。

## 9. 成果物

- [2026-12-01 実験索引](../Experimental_results/2026-12-01/README.md)
- [代表資料](../Experimental_results/2026-12-01/report_assets/README.md)
  - [early_runs_summary.json](../Experimental_results/2026-12-01/report_assets/early_runs_summary.json)
  - [constdir_r01_summary.json](../Experimental_results/2026-12-01/report_assets/constdir_r01_summary.json)
  - [constdir_r02_summary.json](../Experimental_results/2026-12-01/report_assets/constdir_r02_summary.json)
  - [constdir_r03_summary.json](../Experimental_results/2026-12-01/report_assets/constdir_r03_summary.json)
  - [constdir_r04_summary.json](../Experimental_results/2026-12-01/report_assets/constdir_r04_summary.json)
  - [raw_evdev_tests.md](../Experimental_results/2026-12-01/report_assets/raw_evdev_tests.md)
  - [spring_damper_tests.md](../Experimental_results/2026-12-01/report_assets/spring_damper_tests.md)
- [12/01 評定CSV](../Experimental_results/2026-12-01/record_2026-12-01.csv)
- [12/01 RUNBOOK](../Experimental_results/2026-12-01/RUNBOOK.md)
- 元archive（Git管理外）：`~/Downloads/ffb_B_*_20261201_*.tar.xz`、`ffb_status_20261201_*.log`
