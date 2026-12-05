# 2026-12-05 日報：フィールド安全設計と強度ラダー、定常力の連続性を修正

## 1. 到達点

1. **フィールド安全設計（0.05、120ms/50ms）を実施**。`applied=0.05`、`pattern=1`、`direction=-1`、active 385、最長7.8秒。弱いが感じ、コマンド停止後の残留力なし。
2. **強度ラダー（0.10/0.15/0.20/0.25）を実施**。0.10=1/2、0.15=1/3、0.20=3/3、0.25=4/3（強さ/方向）。
3. **120ms + 50ms再uploadは定常力ではパルスになる**と判明。0.20/0.25で「ぐいっぐいっ」と引かれる。
4. **5000ms + `_last_key`（4秒再play）で赤区間内は連続**。r09で0.25が連続して重くなった。
5. **r08の「最初だけ引いて後は軽い」は、`effect_duration_ms=120`のまま4秒再playにしたため**。5000msへ戻して解消。
6. **区間間の0.2〜1.0秒の落ちはrisk状態**（箱が経路外/通り過ぎ）。短い落ちは0.5秒ホールドの候補。
7. **ベンチの最終構成**：0.25 + autocenter 15 + `effect_duration_ms=5000` + 4秒再play。**0.25を採用**（強度の確定）。フィールドの`max_magnitude=0.05`は、安全レビューとコードガード変更が別途必要。

## 2. 作業条件・Git状態

- 作業日は2026-12-05。学校でカメラ・Kobuki・G923を使用。
- カメラPC：`matunuc-NUC13ANHi5:~/theta_ws`、`bird_eye`＋relay、B config（`side_direction`）、`continuous`。
- ハンコンPC：`hsr-Alienware-m16-R2:~/yopi_ws`、`collision_ffb_node` hardware、`autocenter=15`。
- 駆動：`kobuki_launch_no_ffb_follow.py`（ローカルlaunch、`ffb_follow`なし）。
- 前日commit`b097261`。本日分の日報・代表資料・HANDOFF・計画書をcommit/pushする。archiveは`~/Downloads`、Git管理外。

## 3. 実施内容

### 3.1 フィールド安全設計（0.05、120ms/50ms）

- `effect_duration_ms=120`、`_last_key`抑制なし、`max_magnitude=0.05`、autocenter 15。
- applied 0.05、pattern 1、direction -1、active 385、7区間、最長7.8秒。
- 弱いが感じた。停止後の残留力なし。
- fault=true 1件は停止時の`invalid_request:unknown_receiver_token`。主区間はfault false。

### 3.2 強度ラダー（120ms/50ms）

| magnitude | 強さ1-5 | 方向1-5 | 備考 |
|---:|---:|---:|---|
| 0.10 | 1 | 2 | 弱い |
| 0.15 | 1 | 3 | 弱い |
| 0.20 | 3 | 3 | 適度 |
| 0.25 | 4 | 3 | 強い。計画書の絶対上限 |

- すべて`applied`は設定値、`pattern=1`、`direction=-1`、fault 0。
- 0.20/0.25で「ぐいっぐいっ」と短い間隔のパルス。連続性が課題。

### 3.3 連続性の修正

- 120msのeffectを50Hzで再uploadすると、毎回effectが止まり、パルスになる。
- 5000ms + `_last_key`（1秒再play）に戻すと、区間内は改善するが、1秒ごとの再playで脈が残る。
- 4秒再playに変えたr08で「最初だけ引いて後は軽い」。原因は`effect_duration_ms=120`のままだったこと。120msのeffectが切れ、4秒後の再playまで何も出ない。
- `effect_duration_ms=5000`へ戻したr09で、赤区間内は連続。applied 0.25、active 219、区間0.22/3.8/2.13/1.0秒。
- 区間間の0.2〜1.0秒はrisk状態の途切れ。箱が経路外/通り過ぎた区間。

### 3.4 カメラ側

- B `side_direction`、`continuous`、`direction=-1`。
- 箱xは−0.16〜−0.23。corridor内。
- riskはCRITICALが主。`outside_path_confirmation`で短く落ちる区間がある。

## 4. 定量結果

### 4.1 フィールド安全（0.05）

| 項目 | 値 |
|---|---|
| applied | 0.05（385 frame） |
| pattern / direction | 1 / -1 |
| active | 385 |
| 区間 | 0.97 / 1.33 / 7.8 / 0.07 / 0.26 / 0.08 / 2.1 秒 |
| fault | false 1748 / true 1（unknown_receiver_token） |
| 体感 | 弱いが感じる。残留なし |

### 4.2 強度ラダー

| run | magnitude | applied | active | 強さ | 方向 | 連続性 |
|---|---:|---:|---:|---:|---:|---|
| r01 | 0.10 | 0.10 | 244 | 1 | 2 | パルス |
| r02 | 0.15 | 0.15 | 339 | 1 | 3 | パルス |
| r03 | 0.20 | 0.20 | 693 | 3 | 3 | パルス |
| r04 | 0.25 | 0.25 | 427 | 4 | 3 | パルス |
| r09 | 0.25 | 0.25 | 219 | 4 | 3 | **赤区間内は連続** |

### 4.3 連続性

- r05（0.20、5000ms+1s replay）：4区間、gap 0.5/0.17/0.17秒。
- r06（0.25、5000ms+1s replay）：2区間、gap 1.14秒。
- r07（0.25、5000ms+1s replay、箱中央）：4区間、gap 0.37/1.73/0.23秒。
- r08（0.25、4s replay、duration 120）：9区間、最初だけ引いて後は軽い。
- r09（0.25、4s replay、duration 5000）：4区間、赤区間内は連続。

## 5. 判断

1. **フィールドの0.05は弱いが感じ、残留なし**。ただし120ms/50msは高強度でパルスになる。
2. **連続性には長い有限effect + 再playが必要**。ベンチは5000ms + 4秒再play。
3. **強度は0.20=3、0.25=4**。**0.25を採用**。フィールドの`max_magnitude=0.05`は、安全レビューと`INITIAL_HARDWARE_MAX_MAGNITUDE`の変更が別途必要。
4. **区間間の短い落ちはrisk状態**。0.5秒ホールドは将来の候補。箱が本当に経路外なら保持しない。
5. **計画書§7の120ms/50ms前提は定常力には不適**。訂正が必要。
6. **0.25を採用**。フィールドの`max_magnitude=0.05`は、安全レビューとコードガード変更が別途必要。0.25は現時点ではベンチ専用。

## 6. 未実施・課題

- **0.25採用に伴う実装**：`INITIAL_HARDWARE_MAX_MAGNITUDE`の変更可否、フィールド用の連続方式、残留力試験。
- **フィールド用の連続方式**：1000〜2000ms + 再play + watchdog。残留力/Ctrl-C/USB切断の再試験。
- **区間間ホールド**：0.5秒のカメラ側ホールド。箱が経路外なら保持しない設計。
- **`unknown_receiver_token`**：停止時の1件。token経路の確認。
- **unit tests**：カメラPCで1件のerrorが残る。`--skip-tests`で回避中。
- **接地走行**：ベンチは車輪を浮かせた静的試験が中心。接地での知覚は限定的。
- **計画書§9**：FFBなし／大きさのみ／大きさ＋勾配の比較は未実施。

## 7. 次回（2026-12-06以降）

1. 0.25採用に伴う`INITIAL_HARDWARE_MAX_MAGNITUDE`の変更と安全レビュー。
2. フィールド用の連続方式（1000〜2000ms + 再play + watchdog）を決め、0.25で残留力を再試験。
3. 計画書§7を訂正（120ms/50ms → 長い有限effect + 再play）。
4. 問題なければ§9の実験設計へ。

## 8. 測定と推測の区別

**測定**

- フィールド安全0.05のapplied/pattern/direction/active/fault、最長7.8秒、残留なし。
- 強度ラダーのapplied/active、強さ・方向の評判（1被験者・非盲検）。
- r09の赤区間内の連続（applied 0.25、active 219）。
- 区間間のgap（0.2〜1.7秒）とrisk状態（CLEAR/PATH、`outside_path_confirmation`）。

**推測・未確認**

- 「120ms/50msがパルスの原因」は、durationを5000msに戻して連続になったことからの推定。物理トルクの波形は未測定。
- 0.25のフィールドでの知覚・疲労・残留力は未確認。
- 区間間ホールドの効果と安全性は未確認。
- `unknown_receiver_token`の影響範囲は未確認（停止時1件）。
- 物理トルク、JND、長時間疲労は未測定。

## 9. 成果物

- [2026-12-05 実験索引](../Experimental_results/2026-12-05/README.md)
- [実行手順](../Experimental_results/2026-12-05/RUNBOOK.md)
- [代表資料](../Experimental_results/2026-12-05/report_assets/README.md)
  - [field_safety_005_summary.json](../Experimental_results/2026-12-05/report_assets/field_safety_005_summary.json)
  - [magnitude_ladder_summary.json](../Experimental_results/2026-12-05/report_assets/magnitude_ladder_summary.json)
- [評定CSV](../Experimental_results/2026-12-05/record_2026-12-05.csv)
- [12/02 日報](2026-12-02_daily_report.md)
- 元archive（Git管理外）：`~/Downloads/ffb_B_field_safety_120ms_20261205_*.tar.xz`、`ffb_B_bench_magnitude_r01〜r09_20261205_*.tar.xz`
