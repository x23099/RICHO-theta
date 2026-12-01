# 2026-12-01 raw evdev 定常力テスト（ログなし・定性）

`collision_ffb_node`とカメラを通さず、`evdev`で`FF_CONSTANT`を直接出した。
スクリプトは`const_test2.py`（セッション内で作成、Git管理外）。
車輪を浮かせ、`ffset <dev> -g 100 -a 0`の状態で実施。

## 条件

- `ff.Effect(ecodes.FF_CONSTANT, -1, direction, Trigger(0,0), Replay(5000,0), EffectType(ff_constant_effect=Constant(level, Envelope(0,0,0,0))))`
- `level = int(fraction * 32767) * sign`
- `direction`はエフェクトの方向フィールド。

## 結果

| fraction | sign | direction | 結果 |
|---:|---:|---|---|
| 0.4 | +1 | 0x4000 | 左へ端まで回転 |
| 0.4 | -1 | 0x4000 | 右へ端まで回転 |
| 0.8 | +1 | 0x4000 | 左へ端まで回転 |
| 0.8 | +1 | 0 | **動かない** |
| 0.15〜0.40 | +1 | 0x4000 | すべて回転（左） |
| 0.15〜0.30 | -1 | 0x4000 | すべて回転（右） |

## 判断

- G923では**エフェクトの`direction`が0だと定常力が出ない**。`0x4000`で出る。
- 0.15でも回転するため、大きさ0.15自体は知覚可能。
- backendの定常力は`direction=0`だったため、0.15/0.20が無反応だったと推定。
- 0.15〜0.40の符号・方向は一貫。左右差はない。

## 注意

- 車輪を浮かせた静的試験。接地走行の知覚ではない。
- `fftest`は起動時にマスターゲインを75%にし、autocenterを外すことがある。テスト後は`ffset -a`で戻す。
- この表は定性記録で、生ログは残していない。
