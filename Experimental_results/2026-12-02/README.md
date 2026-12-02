# 2026-12-02 G923 定常力の実機動作と強度決定

12/01に特定した`direction=0x4000`をbackendへ適用し、**定常力が実機で動いた**。
0.15で知覚、0.20は少し弱く、**0.25 + autocenter 15が適正**。
autocenter 0ではセンターリングが消え、15で戻ることも確認した。

## 資料

- [代表資料](report_assets/README.md)
  - [r05_summary.json](report_assets/r05_summary.json)
  - [r06_summary.json](report_assets/r06_summary.json)
  - [r07_summary.json](report_assets/r07_summary.json)
  - [r08_summary.json](report_assets/r08_summary.json)
- [評定CSV](record_2026-12-02.csv)
- [12/01の日報](../../Daily_reports/2026-12-01_daily_report.md)
- [12/01の実験索引](../2026-12-01/README.md)

## 結果（要約）

| run | applied | autocenter | pattern | direction | active | fault | 体感 |
|---|---:|---:|---|---|---:|---:|---|
| r05 | 0.15 | 0 | 1 | -1 | 424 | 0 | 感じる。右へ引く。センター戻らず |
| r06 | 0.20 | 0 | 1 | -1 | 436 | 0 | 少し弱い |
| r07 | 0.25 | 0 | 1 | -1 | 200 | 0 | ちょうどよい。センター戻らず |
| r08 | 0.25 | 15 | 1 | -1 | 501 | 0 | ちょうどよい。センター戻る |

- 箱は左（x median −0.17 m）、corridor内、`direction=-1`。
- 符号：`direction=-1` = 左切りを重くする（右向きトルク）。`constant_direction_sign=+1`。
- `fault`は全run 0。

## 判断

- **0.25 + autocenter 15がベンチの確定値**。0.30は計画書の絶対上限0.25を超えるため、今回は不要。
- フィールドの`max_magnitude=0.05`は不変。
- 今回は`effect_duration_ms=5000`と`_last_key`で動いている。**フィールド安全設計（120ms + 50ms）は次回**。
- `Effect.direction=0`ではG923に定常力が出ない。計画書§5.2の前提を訂正する。
- `ffb_follow.make_bump_constant_effect`も同じ修正が必要か確認する。

## 次

1. フィールド安全設計：`effect_duration_ms=120`、`_last_key`抑制を外す、0.05で動作確認。
2. 動けば120ms/50msに戻す。動かなければdurationを500ms程度にしてwatchdog 0.1sとセットで更新。
3. 計画書に2026-12-02追記（0x4000、符号確定、0.25/autocenter 15、120ms/50msの再検討）。
4. 計画書§9の実験設計（FFBなし／大きさのみ／大きさ＋勾配）へ。

## 元archive（Git管理外）

`~/Downloads/`の`ffb_B_constdir_r05_20261202_182345_887.tar.xz`、
`ffb_B_constdir_r06_20261202_183657_494.tar.xz`、
`ffb_B_constdir_r07_20261202_183848_941.tar.xz`、
`ffb_B_constdir_r08_20261202_185430_920.tar.xz`。
status logは`ffb_status_20261202_r05.log`〜`r08.log`。
