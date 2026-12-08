# 2026-12-08 日報：0.25のフィールド安全レビュー、challenge 0.1で連続、低速度フィールドで安全確認

## 1. 到達点

1. **0.25のベンチ連続力を確認**。r01（challenge 0.06）はwatchdog 59/token 22で68区間に断続。relayの`challenge_max_age_sec`を**0.06→0.1**にしたr02は**fault 0**、9.7秒・8.0秒の連続区間になった。
2. **0.25で残留力なし**。CLEAR/Ctrl-C/USBで力が残らないことを確認。
3. **2000ms + 1.5秒再play（r03）も連続**。体感は5000ms + 4秒と同じ。差は残留リスクの上限が5秒→2秒になること。
4. **低速度フィールド（r04）で0.25を確認**。active 1116、CRITICAL 240/205 frame、direction +1（箱右）、意図しない操舵なし。断続はrisk状態（33区間）とwatchdog 21/token 3。
5. **0.25をフィールド上限として採用**。`VERIFIED_HARDWARE_MAX_MAGNITUDE=0.25`。通常運用は0.05。
6. **残る断続の原因を特定**。risk状態の短い落ち（0.1〜0.6秒）とwatchdog/token。**0.5秒ホールドが次の候補**。長いgap（1.9〜2.7秒）は箱が経路外なので保持しない。

## 2. 作業条件・Git状態

- 作業日は2026-12-08。学校でカメラ・Kobuki・G923を使用。
- カメラPC：`matunuc-NUC13ANHi5:~/theta_ws`、`bird_eye`＋relay、B config（`side_direction`）、`continuous`、`challenge_max_age=0.1`。
- ハンコンPC：`hsr-Alienware-m16-R2:~/yopi_ws`、`collision_ffb_node` hardware、`autocenter=15`、`max_magnitude=0.25`、`effect_duration_ms=2000/5000`。
- 駆動：`kobuki_launch_no_ffb_follow.py`（ローカルlaunch）。
- 前日commit`4e61163`（12/08 RUNBOOK）。本日分の日報・代表資料・HANDOFF・計画書をcommit/pushする。archiveは`~/Downloads`、Git管理外。

## 3. 実施内容

### 3.1 フェーズA：ベンチ静的、0.25、5000ms + 4秒

- r01（13:21）：challenge 0.06のまま。applied 0.25、active 840、**fault 81**（watchdog 59、token 22）、68区間、最長1.73秒。断続。
- relayの`collision_ffb_challenge_max_age_sec`を0.06→0.1、adapterのchallenge 0.1、watchdog 0.1に修正。
- r02（14:47）：**fault 0**、active 622、5区間、最長**9.7秒**、8.0秒。連続。
- CLEAR/Ctrl-C/USBで残留なし。
- **watchdog 0.2は上限で拒否**（`0 < challenge_max_age_sec <= 0.100`）。0.1で運用。

### 3.2 フェーズB：2000ms + 1.5秒

- r03（15:09）：`effect_duration_ms=2000`、`_last_key`再play 1.5秒。
- applied 0.25、active 359、fault 2（token 2）、8区間、最長3.0秒。
- 体感はr02と同じ。**差は残留リスクの上限5秒→2秒**。

### 3.3 フェーズC：低速度フィールド、0.25、2000ms

- r04（15:31）：`BENCH=false`、`MAG=0.25`、`DURATION=2000`。
- applied 0.25、active 1116、direction +1（箱右 x +0.219）、CRITICAL 240/205 frame、WARNING 1027。
- 速度中央0.198 m/s、距離0.89 m、TTC最小1.491秒。赤は短く、GUIで見落としやすい。
- fault 24（watchdog 21、token 3）、33区間、最長8.13秒。
- 意図しない操舵・操作の妨げなし。赤の判定はユーザーが確認済み。

### 3.4 コード変更

- `VERIFIED_HARDWARE_MAX_MAGNITUDE`：0.05→**0.25**（フィールド上限）。
- `INITIAL_HARDWARE_MAX_MAGNITUDE`：0.25（0.25超の初期テスト閾値）。
- relay：`collision_ffb_challenge_max_age_sec` 0.06→**0.1**。
- `_last_key`再play：4.0→**1.5**（2000ms用）。
- 固定スクリプト`scripts/ffb/`（ハンコン/カメラ）を追加。

## 4. 定量結果

### 4.1 フェーズ

| phase | run | duration | applied | active | fault | 内訳 | 区間数 | 最長 | 箱x |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| A | r01 | 5000 | 0.25 | 840 | 81 | watchdog 59 / token 22 | 68 | 1.73 | +0.155 |
| A | r02 | 5000 | 0.25 | 622 | **0** | - | 5 | **9.7** | +0.244 |
| B | r03 | 2000 | 0.25 | 359 | 2 | token 2 | 8 | 3.0 | +0.197 |
| C | r04 | 2000 | 0.25 | 1116 | 24 | watchdog 21 / token 3 | 33 | 8.13 | +0.219 |

### 4.2 カメラ側（r04）

- risk：CRITICAL 240、WARNING 1027、CLEAR 1180、PATH 168。
- corridor 1391/2615、direction +1。
- 速度中央0.198 m/s、距離0.89 m、TTC最小1.491秒。

## 5. 判断

1. **commandの断続の主因はrelayのchallenge鮮度0.06秒**。0.1秒でfault 0、9.7秒の連続。watchdog 0.2は上限で不可、0.1で十分。
2. **0.25はベンチで連続、残留なし**。2000ms + 1.5秒でも体感は同じで、残留リスクの上限が2秒に短縮。
3. **低速度フィールドでも0.25は危険な操舵を生まない**。active 1116、CRITICAL 205、direction +1。
4. **0.25をフィールド上限として採用**。`VERIFIED_HARDWARE_MAX_MAGNITUDE=0.25`。通常運用は0.05。
5. **残る断続はrisk状態の短い落ちとwatchdog/token**。0.5秒ホールドが次の候補。長いgapは箱が経路外なので保持しない。
6. **低速度の赤は短い**。CRITICALの持続確認には箱0.7〜0.8 m、または0.3〜0.4 m/sが望ましい。

## 6. 未実施・課題

- **0.5秒ホールド**：riskの短い落ちを橋渡し。箱がcorridor内のときだけ保持。
- **watchdog/tokenの残り**：r04で21+3。relay diagnosticsで理由を確認。
- **赤の持続確認**：箱0.7〜0.8 m、または0.3〜0.4 m/sで0.25の連続性を再確認。
- **長時間・疲労**：0.25の連続使用は未確認。
- **計画書§9**：FFBなし／大きさのみ／大きさ＋勾配の比較は未実施。
- **unit tests**：カメラPCで1件のerrorが残る。`--skip-tests`で回避中。

## 7. 次回（2026-12-09以降）

1. 0.5秒ホールドを実装し、0.25のフィールドで短いgapが減るか確認。
2. relay diagnosticsでwatchdog/tokenの残りを確認。
3. 箱0.7〜0.8 mまたは0.3〜0.4 m/sで、CRITICALを持続させて0.25を再確認。
4. 問題なければ§9の実験設計へ。

## 8. 測定と推測の区別

**測定**

- r01〜r04のapplied/active/fault内訳/区間数/最長。
- r02のCLEAR/Ctrl-C/USB残留なし。
- r04のCRITICAL 240/205、active 1116、direction +1、意図しない操舵なし。
- 速度0.198 m/s、距離0.89 m、TTC最小1.491秒。
- コード変更（VERIFIED 0.25、challenge 0.1、replay 1.5）。

**推測・未確認**

- 「challenge 0.06が断続の主因」は、0.1でfault 0になったことからの推定。物理的なcommand受信ログは未取得。
- 0.5秒ホールドの効果と安全性は未確認。
- 0.25の長時間・疲労、接地走行の知覚は未確認。
- 物理トルク、JNDは未測定。1被験者・非盲検。

## 9. 成果物

- [2026-12-08 実験索引](../Experimental_results/2026-12-08/README.md)
- [実行手順](../Experimental_results/2026-12-08/RUNBOOK.md)
- [固定スクリプト](../scripts/ffb/README.md)
- [代表資料](../Experimental_results/2026-12-08/report_assets/README.md)
  - [phases_summary.json](../Experimental_results/2026-12-08/report_assets/phases_summary.json)
- [評定CSV](../Experimental_results/2026-12-08/record_2026-12-08.csv)
- [12/05 日報](2026-12-05_daily_report.md)
- 元archive（Git管理外）：`~/Downloads/ffb_B_field_safety_r01〜r04_20261208_*.tar.xz`
