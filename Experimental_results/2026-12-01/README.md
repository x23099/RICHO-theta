# 2026-12-01 G923 定常力の無反応切り分け

11/26の続き。0.15/0.20の実機テスト、`fftest`、raw `evdev`、Spring/Damperを確認し、
**G923の定常力は`direction`フィールドが`0x4000`でないと出ない**と特定した。
backendは`direction=0`だったため、0.15/0.20が無反応だったと推定する。
ただしbackendに`0x4000`を入れても、`_last_key`の再upload抑制を入れても、実機はまだ無反応。
level変換と再生経路が次の確認点。

## 資料

- [実行手順（1201v1でcommit済み）](RUNBOOK.md)
- [評定CSV](record_2026-12-01.csv)
- [代表資料](report_assets/README.md)
  - [early_runs_summary.json](report_assets/early_runs_summary.json)
  - [constdir_r01_summary.json](report_assets/constdir_r01_summary.json)
  - [constdir_r02_summary.json](report_assets/constdir_r02_summary.json)
  - [constdir_r03_summary.json](report_assets/constdir_r03_summary.json)
  - [constdir_r04_summary.json](report_assets/constdir_r04_summary.json)
  - [raw_evdev_tests.md](report_assets/raw_evdev_tests.md)
  - [spring_damper_tests.md](report_assets/spring_damper_tests.md)
- [11/26の日報](../../Daily_reports/2026-11-26_daily_report.md)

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
- `applied_magnitude`は正規化値。実デバイスのint16 levelではない。

## 判断

- **`direction=0`はG923で定常力が出ない**。raw testで`0x4000`は0.15〜0.40で回転、`0`は0.8でも無反応。
- raw testでは0.15が回転するため、大きさ0.15自体は知覚可能。
- backendに`0x4000`を入れても無反応。`FF_MAGNITUDE_MAX`（level変換）と`_last_key`のstop時リセットを確認する。
- Springは`center`のみ有効。coeff/左右非対称は知覚できない。
- Damperは固定ドラッグ。速度比例にはならない。
- フィールドの`max_magnitude=0.05`は不変。0.15/0.20はベンチ専用。

## 次

1. `FF_MAGNITUDE_MAX`、`ABSOLUTE_MAX_NORMALIZED_MAGNITUDE`を確認。32767でなければlevelが小さい。
2. `_last_key`が`stop`/`close`でリセットされるか確認。されなければ2回目以降がスキップされる。
3. `FF_MAGNITUDE_MAX`が32767なら、backendを単体で動かして0.15を3秒出し、rawと同じか確認。
4. 0.20の再試験は、levelと再生経路の確定後。

## 元archive（Git管理外）

`~/Downloads/`の`ffb_B_015_gain100_r01_20261201_154530_609.tar.xz`、
`ffb_B_020_gain100_r01_20261201_154704_593.tar.xz`、
`ffb_B_020_gain100_r02_20261201_162513_720.tar.xz`、
`ffb_B_constdir_r01_20261201_195959_482.tar.xz`、
`ffb_B_constdir_r02_20261201_201145_140.tar.xz`、
`ffb_B_constdir_r03_20261201_203750_678.tar.xz`、
`ffb_B_constdir_r04_20261201_205109_106.tar.xz`。
status logは`ffb_status_20261201_*.log`。
