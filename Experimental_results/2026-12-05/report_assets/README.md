# 2026-12-05 代表資料：フィールド安全設計と強度ラダー

12/05は、フィールド安全設計（0.05、120ms/50ms）と、強度ラダー（0.10〜0.25）、
定常力の連続性の修正を行った。中心的な発見は、**120ms + 50ms再uploadは定常力では
パルスになり、5000ms + 4秒再playで赤区間内が連続になる**こと。

## 資料

| ファイル | 出典 | 用途 |
|---|---|---|
| [field_safety_005_summary.json](field_safety_005_summary.json) | `ffb_status_20261203_field_safety.log` + `ffb_B_field_safety_120ms_20261205_141806_697.tar.xz` | 0.05、120ms/50ms。applied 0.05、385 active、fault 1 |
| [magnitude_ladder_summary.json](magnitude_ladder_summary.json) | `ffb_status_20261203r01`〜`r04`、`r09` + 各archive | 0.10/0.15/0.20/0.25の強度・方向・連続性 |

## 方法

- `ffb_status`のYAMLブロックを解析し、`output_active=true`のframeを集計。
- `detections.csv`はarchiveから抽出し、risk/corridor/box xを集計。
- 強度・方向の評定は1被験者・非盲検の主観1〜5。物理トルクは未測定。

## 結果（要約）

### フィールド安全（0.05、120ms/50ms）

- applied 0.05、pattern 1、direction -1、active 385、最長7.8秒。
- 弱いが感じた。コマンド停止後の残留力なし。
- fault=true 1件は停止時の`invalid_request:unknown_receiver_token`。主区間はfault false。

### 強度ラダー

| magnitude | 強さ1-5 | 方向1-5 | 連続性 |
|---:|---:|---:|---|
| 0.10 | 1 | 2 | 120ms/50msでパルス |
| 0.15 | 1 | 3 | パルス |
| 0.20 | 3 | 3 | パルス。5000msで連続（r05） |
| 0.25 | 4 | 3 | パルス。5000ms+4s replayで赤区間内は連続（r09） |

### 連続性の修正

- 120msのeffectを50Hzで再uploadすると、毎回effectが止まり、パルスになる。
- 5000ms + `_last_key`（4秒再play）で、赤区間内は連続。r09は`applied=0.25`、active 219、
  区間0.22/3.8/2.13/1.0秒。区間間の0.2〜1.0秒はrisk状態の途切れ（箱が経路外/通り過ぎ）。
- r08で「最初だけ引いて後は軽い」は、`effect_duration_ms=120`のまま4秒再playにしたため。
  5000msへ戻して解消。

## 判断

- フィールドの0.05は弱いが感じ、残留なし。ただし120ms/50msは高強度でパルスになる。
- 連続性には**5000ms + 4秒再play**（ベンチ）が必要。フィールドは1000〜2000ms程度の
  有限effect + 再play + watchdogを検討。
- 強度は0.20=3、0.25=4。フィールド候補は0.20（安全余裕）または0.25（計画書の絶対上限）。
- 区間間の短い落ちはrisk状態。0.5秒ホールドは将来の候補。箱が本当に経路外なら保持しない。

## 注意

- 1被験者・非盲検。物理トルク・JND・長時間疲労は未測定。
- 0.05はフィールド上限。0.20/0.25はベンチ専用で、フィールド上限の変更は安全レビューが必要。
- archiveは`~/Downloads`、Git管理外。
