# 2026-12-08 0.25のフィールド安全レビュー

12/08は、0.25をフィールドで使えるかを、ベンチ静的→低速度フィールドの順で確認した。
**challengeの鮮度0.06秒がcommandの断続の原因**で、0.1秒にするとfault 0で連続。
0.25は残留力なし、低速度フィールドでも意図しない操舵なし。**0.25をフィールド上限として採用**。

## 資料

- [実行手順](RUNBOOK.md)
- [固定スクリプト](../../scripts/ffb/README.md)
- [代表資料](report_assets/README.md)
  - [phases_summary.json](report_assets/phases_summary.json)
- [評定CSV](record_2026-12-08.csv)
- [12/05の日報](../../Daily_reports/2026-12-05_daily_report.md)

## 結果（要約）

| phase | run | duration | applied | active | fault | 内訳 | 区間数 | 最長 | 箱x |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| A | r01 | 5000 | 0.25 | 840 | 81 | watchdog 59 / token 22 | 68 | 1.73 | +0.155 |
| A | r02 | 5000 | 0.25 | 622 | **0** | - | 5 | **9.7** | +0.244 |
| B | r03 | 2000 | 0.25 | 359 | 2 | token 2 | 8 | 3.0 | +0.197 |
| C | r04 | 2000 | 0.25 | 1116 | 24 | watchdog 21 / token 3 | 33 | 8.13 | +0.219 |

- r01→r02で、relayの`challenge_max_age_sec`を0.06→**0.1**にしただけでfault 0。9.7/8.0秒の連続。
- r02は0.25で連続、CLEAR/Ctrl-C/USBの残留なし。
- r03（2000ms + 1.5秒）も連続。体感はr02と同じ。差は残留リスクの上限5秒→2秒。
- r04は低速度フィールド。CRITICAL 240/205 frame、active 1116、direction +1（箱右）、意図しない操舵なし。
- 断続はrisk状態（33区間）とwatchdog 21/token 3。低速度でTTC最小1.491秒、赤は短い。

## 判断

- **0.25をフィールド上限として採用**（通常運用は0.05）。`VERIFIED_HARDWARE_MAX_MAGNITUDE=0.25`。
- challengeの許容は**0.1秒**（0.06は厳しすぎた）。watchdogは0.1（0.2は上限で拒否）。
- 2000ms + 1.5秒はフィールド候補。残留リスクの上限2秒、体感は5000msと同じ。
- 残る断続はrisk状態の短い落ち（0.1〜0.6秒）とwatchdog/token。**0.5秒ホールドが次の候補**。
- 長いgap（1.9〜2.7秒）は箱が経路外なので保持しない。

## 次

1. **0.5秒ホールド**：riskが短く落ちても、箱がcorridor内ならFFB activeを保持。0.1〜0.6秒のgapを橋渡し。
2. watchdog/tokenの残り（r04で21+3）を減らす。relay diagnosticsで理由を確認。
3. 赤を持続させる条件（箱0.7〜0.8 m、または0.3〜0.4 m/s）で、0.25のフィールド連続性を再確認。
4. 計画書§9の実験設計へ。

## 元archive（Git管理外）

`~/Downloads/`の`ffb_B_field_safety_r01_20261208_132159_656.tar.xz`、
`ffb_B_field_safety_r02_20261208_144959_785.tar.xz`、
`ffb_B_field_safety_r03_20261208_150930_797.tar.xz`、
`ffb_B_field_safety_r04_20261208_153154_754.tar.xz`。
status logは`ffb_status_20261208_132149.log`、`144740`、`150907`、`153122`。
