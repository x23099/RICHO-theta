# 2026-12-01 代表資料：定常力のdirection切り分けとbackend修正

今日の中心は、**G923の定常力が`direction`フィールド0では出ない**と特定したこと。
`fftest`の逆アセンブルで`direction=0x4000`を見つけ、rawの`FF_CONSTANT`で再現した。
backendは`direction=0`だったため、0.15/0.20の実機テストは無反応だったと推定する。

## 資料

| ファイル | 出典 | 用途 |
|---|---|---|
| [early_runs_summary.json](early_runs_summary.json) | `ffb_status_20261201_B015.log` / `B020r02.log` | 0.15、0.152（タイプミス）、0.20 r02のapplied/pattern/direction |
| [constdir_r01_summary.json](constdir_r01_summary.json) | `ffb_status_20261201_2000.log` + `ffb_B_constdir_r01_...tar.xz` | direction=0x4000適用後。applied 0.15、active 362 |
| [constdir_r02_summary.json](constdir_r02_summary.json) | `ffb_status_20261201_2011.log` + `ffb_B_constdir_r02_...tar.xz` | autocenter 0。applied 0.15、active 412 |
| [constdir_r03_summary.json](constdir_r03_summary.json) | `ffb_status_20261201_2035.log` + `ffb_B_constdir_r03_...tar.xz` | effect_duration_ms=5000。applied 0.15、active 507 |
| [constdir_r04_summary.json](constdir_r04_summary.json) | `ffb_status_20261201_2050.log` + `ffb_B_constdir_r04_...tar.xz` | 同一値の再upload抑制。applied 0.15、active 543、fault 11 |
| [raw_evdev_tests.md](raw_evdev_tests.md) | `const_test2.py`（Git管理外） | direction=0x4000で0.15〜0.40が回転、direction=0では無反応 |
| [spring_damper_tests.md](spring_damper_tests.md) | `fftest` / `spring_test.py` / `spring_asym.py` | Springはcenterのみ、Damperは固定ドラッグ |

## 方法

- `ffb_status`ログはYAMLブロックを解析し、`output_active=true`のframeだけを集計。
- `detections.csv`は各archiveから抽出し、risk/FFB active/requested/direction/corridorを集計。
- `applied_magnitude`は**正規化値**（0〜1）で、デバイスへ送るint16 levelではない。
- `fault=true`はr04の末尾11件。reasonは`invalid_request:unknown_receiver_token`。

## 結果（要約）

| run | applied | pattern | direction | active | fault | 体感 |
|---|---:|---|---|---:|---:|---|
| 0.15 | 0.15 | 1 | -1 | 121 | 0 | なし |
| 0.152（タイプミス） | 0.152 | 1 | -1 | 112 | 0 | なし |
| 0.20 r02 | 0.20 | 1 | -1 | 108+3 | 0 | なし |
| constdir r01 | 0.15 | 1 | -1 | 362 | 0 | なし |
| constdir r02（autocenter 0） | 0.15 | 1 | -1 | 412 | 0 | なし |
| constdir r03（duration 5000） | 0.15 | 1 | -1 | 507 | 1 | なし |
| constdir r04（replay抑制） | 0.15 | 1 | -1 | 543 | 11 | なし |

- カメラ側は全runで`side_direction`、`continuous`、`direction=-1`、corridor内。
- raw testでは`direction=0x4000`で0.15が回転。backendの無反応は、**direction=0**だけでは説明しきれない。
- backendのlevel変換、`_last_key`のstop時リセット、ノードのstopが次の確認点。

## 注意

- 体感は1被験者・非盲検。物理量（トルク）は未測定。
- `applied_magnitude`は正規化値。`FF_MAGNITUDE_MAX`が32767でない場合、実levelは小さい。
- `usable_for_ffb=false`。フィールドの`max_magnitude=0.05`は不変。
- archiveは`~/Downloads`、Git管理外。動画・スクリーンキャストは含めない。
