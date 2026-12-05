# 2026-12-05 フィールド安全設計と強度ラダー

12/05は、フィールド安全設計（0.05、120ms/50ms）と、強度ラダー（0.10〜0.25）、
定常力の連続性の修正を行った。中心的な発見は、**120ms + 50ms再uploadは定常力では
パルスになり、5000ms + 4秒再playで赤区間内が連続になる**こと。

## 資料

- [実行手順](RUNBOOK.md)
- [評定CSV](record_2026-12-05.csv)
- [代表資料](report_assets/README.md)
  - [field_safety_005_summary.json](report_assets/field_safety_005_summary.json)
  - [magnitude_ladder_summary.json](report_assets/magnitude_ladder_summary.json)
- [12/02の日報](../../Daily_reports/2026-12-02_daily_report.md)

## 結果（要約）

### フィールド安全（0.05、120ms/50ms）

- applied 0.05、pattern 1、direction -1、active 385、最長7.8秒。
- 弱いが感じた。コマンド停止後の残留力なし。
- fault=true 1件は停止時の`unknown_receiver_token`。主区間はfault false。

### 強度ラダー

| magnitude | 強さ1-5 | 方向1-5 | 連続性 |
|---:|---:|---:|---|
| 0.10 | 1 | 2 | 120ms/50msでパルス |
| 0.15 | 1 | 3 | パルス |
| 0.20 | 3 | 3 | パルス。5000msで連続（r05） |
| 0.25 | 4 | 3 | パルス。5000ms+4s replayで赤区間内は連続（r09） |

### 連続性

- 120msのeffectを50Hzで再uploadすると、毎回effectが止まり、パルスになる。
- 5000ms + `_last_key`（4秒再play）で、赤区間内は連続。
- r08の「最初だけ引いて後は軽い」は、`effect_duration_ms=120`のまま4秒再playにしたため。
  5000msへ戻して解消。
- 区間間の0.2〜1.0秒はrisk状態の途切れ（箱が経路外/通り過ぎ）。

## 判断

- フィールドの0.05は弱いが感じ、残留なし。ただし120ms/50msは高強度でパルスになる。
- 連続性には**5000ms + 4秒再play**（ベンチ）が必要。フィールドは1000〜2000ms程度の
  有限effect + 再play + watchdogを検討。
- 強度は0.20=3、0.25=4。**0.25を採用**。フィールドの`max_magnitude=0.05`は、安全レビューとコードガード変更が別途必要。
- 区間間の短い落ちはrisk状態。0.5秒ホールドは将来の候補。箱が本当に経路外なら保持しない。

## 次

1. 0.25採用に伴う`INITIAL_HARDWARE_MAX_MAGNITUDE`の変更と安全レビュー。
2. フィールド用の連続方式：1000〜2000ms + 再play + watchdog。残留力/Ctrl-C/USB切断を再試験。
3. 計画書§7の120ms/50ms前提を訂正（12/05追記）。
4. 計画書§9の実験設計へ。

## 元archive（Git管理外）

`~/Downloads/`の`ffb_B_field_safety_120ms_20261205_141806_697.tar.xz`、
`ffb_B_bench_magnitude_r01〜r09_20261205_*.tar.xz`。
status logは`ffb_status_20261203_field_safety.log`、`ffb_status_20261203r01〜r09.log`。
