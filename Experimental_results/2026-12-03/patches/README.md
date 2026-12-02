# ffb_follow の bump 効果に `0x4000` を入れるパッチ

12/02の実機結果で、G923の`FF_CONSTANT`は**effectの`direction`が`0x4000`でないと力が出ない**と確定した。
`ffb_follow.make_bump_constant_effect`（`ffb_follow.py` の約3155行）は`direction=0`のままなので、
bumpが効いていない可能性がある。

このパッチは**その関数だけ**を`0x4000`に変える。ハンコンPC（hsr）で適用する。

## 適用

```bash
python3 Experimental_results/2026-12-03/patches/patch_ffb_follow_bump.py
python3 -m py_compile ~/yopi_ws/src/oit/oit/ffb_follow.py
grep -n -A8 "def make_bump_constant_effect" ~/yopi_ws/src/oit/oit/ffb_follow.py | head -20
cd ~/yopi_ws && colcon build --base-paths src --packages-select oit && source install/setup.bash
```

`FF_CONSTANT`の下が`0x4000,`になっていればOK。バックアップは
`~/yopi_ws/src/oit/oit/ffb_follow.py.bak_bump`。

## 確認

- 通常走行（`ffb_follow`）で、bump（段差のキック）が以前より感じられるか。
- 車輪を浮かせた状態で、低速・短時間から。
- bumpは瞬間的な定常力。強さは`bump_kick_*`の設定に従う。

## 戻す

```bash
cp ~/yopi_ws/src/oit/oit/ffb_follow.py.bak_bump ~/yopi_ws/src/oit/oit/ffb_follow.py
python3 -m py_compile ~/yopi_ws/src/oit/oit/ffb_follow.py
cd ~/yopi_ws && colcon build --base-paths src --packages-select oit && source install/setup.bash
```

## 注意

- **このパッチは未適用**。次回のハンコン作業で適用する。
- bumpが以前から感じられていたなら、`ffb_follow`は別の経路（periodic等）で出している可能性がある。適用前に`make_bump_constant_effect`の呼び出し元を確認する。
- パッチが`pattern not found`で止まった場合は、関数の現物を貼って個別に合わせる。
- 0.25のベンチ設定や`collision_ffb_backend`には触れない。
