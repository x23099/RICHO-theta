# 2026-12-11 オフライン：0.5秒ホールドのconfigとテスト

> 卒論本実験の設計は[EXPERIMENT_DESIGN.md](EXPERIMENT_DESIGN.md)。

12/08の低速度フィールドで、赤区間が33個に分かれ、0.1〜0.6秒の短いgapが残った。
原因はrisk状態のrelease（`outside_path_confirmation`、`not_approaching`、`ttc_safe`）が
3 frame（30Hzで0.1秒）で確定すること。**releaseの確定を15 frame（0.5秒）に伸ばす**ことで、
短い落ちを橋渡しする。

## 実装（コード変更なし）

既存の`CollisionRiskHysteresis`の`warning_clear_frames`を3→**15**にする。
`bird_eye_config`の`blue_collision_warning_clear_frames`で設定する。

- config variant：`src/bird_eye_config_ttc_v12_ffb_reliability_hold05_20261211.json`
  - v12の`blue_collision_warning_clear_frames`だけ15へ変更
  - `warning_hold_sec=0.8`（invalid measurement用）はそのまま
- テスト：`tests/test_collision_risk.py`
  - `test_half_second_clear_frames_hold_brief_outside_path_drop`
  - CRITICAL→CLEAR（outside_path）で14 frameはCRITICALを保持、15 frameでCLEAR
- 全テスト：2350 tests, OK (skipped=6)

## 挙動

- releaseの確定が0.5秒になる。短い0.1〜0.6秒の落ちは保持される。
- 長いgap（1.9〜2.7秒、箱が経路外/通り過ぎ）は0.5秒後にreleaseされる。
- `outside_path`（箱がcorridor外）にも適用される。**箱が本当に経路外なら0.5秒後に力が消える**。
- `not_approaching`（速度/操舵）と`ttc_safe`も0.5秒保持。安全側のtrade-offとして許容する。

## 次の実機

1. variantからB configを生成:
   ```bash
   $PY Experimental_results/2026-11-24/ffb_policy_comparison_r01/make_condition_configs.py \
     --base src/bird_eye_config_ttc_v12_ffb_reliability_hold05_20261211.json \
     --output-dir recordings/2026-12-11/hold05_r01/configs
   ```
2. B configの`collision_ffb_cadence=continuous`を確認。
3. 0.25、2000ms + 1.5秒、低速度フィールド（箱0.7〜0.8 mまたは0.3〜0.4 m/s）で1〜2アプローチ。
4. 12/08 r04の33区間・短いgapが減るか。`fault`（watchdog/token）も確認。
5. 長いgap（箱が経路外）で0.5秒後にreleaseされるか。

## 安全・限界

- frame-based。30Hzで0.5秒。カメラのframe rateが落ちると保持時間が延びる。
- release全般（outside_path/not_approaching/ttc_safe）に適用。箱が本当に経路外でも0.5秒残る。
- 0.25はフィールド上限として採用済み。通常運用は0.05。
- 0.5秒は12/08の短いgap（0.1〜0.6秒）を対象にした値。0.6秒のgapは0.1秒残る。
- corridor内だけに限定したhold（corridor hysteresis）は、より安全だが未実装。今回の0.5秒はその前段。
