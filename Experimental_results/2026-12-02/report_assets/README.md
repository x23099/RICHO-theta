# 2026-12-02 代表資料：定常力の実機動作、0.25 + autocenter 15で確定

今日の核心は、**backendの定常力effectに`direction=0x4000`を入れて実機で動いた**こと。
`direction=0`ではG923に定常力が出ない。0x4000で0.15が知覚でき、0.20は少し弱く、0.25が適正。
autocenter 0ではセンターリングが消え、15で戻ることも確認した。

## 資料

| ファイル | 出典 | 用途 |
|---|---|---|
| [r05_summary.json](r05_summary.json) | `ffb_status_20261202_r05.log` + `ffb_B_constdir_r05_...tar.xz` | 0x4000修正後の初成功。applied 0.15、424 active、fault 0 |
| [r06_summary.json](r06_summary.json) | `ffb_status_20261202_r06.log` + `ffb_B_constdir_r06_...tar.xz` | 0.20。少し弱い。applied 0.20、436 active、fault 0 |
| [r07_summary.json](r07_summary.json) | `ffb_status_20261202_r07.log` + `ffb_B_constdir_r07_...tar.xz` | 0.25。適正。applied 0.25、200 active、fault 0 |
| [r08_summary.json](r08_summary.json) | `ffb_status_20261202_r08.log` + `ffb_B_constdir_r08_...tar.xz` | autocenter 15 + 0.25で確定。applied 0.25、501 active、fault 0 |

## 方法

- `ffb_status`ログのYAMLブロックを解析し、`output_active=true`のframeだけを集計。
- `detections.csv`は各archiveから抽出し、risk/FFB active/requested/direction/corridorを集計。
- `applied_magnitude`は**正規化値**。`FF_MAGNITUDE_MAX=0x7FFF`なので、0.25→8191（int16 level）。
- 体感は1被験者・非盲検。物理トルクは未測定。

## 結果（要約）

| run | applied | autocenter | pattern | direction | active | fault | 体感 |
|---|---:|---:|---|---|---:|---:|---|
| r05 | 0.15 | 0 | 1 | -1 | 424 | 0 | 感じる。右へ引く。センター戻らず |
| r06 | 0.20 | 0 | 1 | -1 | 436 | 0 | 少し弱い |
| r07 | 0.25 | 0 | 1 | -1 | 200 | 0 | ちょうどよい。センター戻らず |
| r08 | 0.25 | 15 | 1 | -1 | 501 | 0 | ちょうどよい。センター戻る |

- 全runで箱は左（x median −0.17 m）、corridor内、`direction=-1`。
- 符号は計画書§5.2どおり：`direction=-1` = 左切りを重くする（右向きトルク）。`constant_direction_sign=+1`で確定。
- `fault`は全run 0。12/01の`unknown_receiver_token`は再発していない。

## 判断

- **0.25 + autocenter 15がベンチの確定値**。0.20は少し弱い。
- 0.30は計画書§7の絶対上限0.25を超える。0.25が適正なので、0.30は不要と判断。
- フィールドの`max_magnitude=0.05`は不変。0.25はベンチ専用。
- 今回は`effect_duration_ms=5000`と`_last_key`の再upload抑制で動いている。**フィールド安全設計（120ms + 50ms）は次回**。
- `Effect.direction=0`ではG923に定常力が出ない。計画書§5.2の前提を訂正する必要がある。
- `ffb_follow.make_bump_constant_effect`も`direction=0`なので、bumpが出ない可能性。要確認。

## 注意

- 車輪を浮かせる/低速で実施。接地走行の知覚は限定的。
- `usable_for_ffb=false`。物理量ではなく、体感とログの記録。
- archiveは`~/Downloads`、Git管理外。
