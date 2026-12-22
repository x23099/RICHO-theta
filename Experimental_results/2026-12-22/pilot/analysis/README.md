# 予備・本実験の解析スクリプト（2026-12-22版）

正本の定義は [EXPERIMENT_DESIGN.md](../../../2026-12-11/EXPERIMENT_DESIGN.md) §4・§6。
すべてオフライン解析用で、FFB・制御・ROSには接続しない。Python 3（標準ライブラリのみで動作。
検定は `scipy` があれば実行、無ければ p 値なしで記述統計のみ）。

| スクリプト | 入力 | 主な出力 |
|---|---|---|
| `analyze_approaches.py` | 条件ごとの intent JSONL（`cone_ffb_intent.jsonl`） | アプローチ単位のΔyaw_away・回避開始・危険方向操作・最小横位置など（CSV） |
| `lane_deviation.py` | `/odom` pose CSV（`src/log_odom_pose.py`） | 周回ごとのレーン逸脱（最大・平均横ずれ、逸脱距離・時間、逸脱0/1） |
| `summarize_ratings.py` | 評定CSV・選好CSV（`forms/*_template.csv`） | 条件別の記述統計、対応のあるWilcoxon（Holm補正）、選好集計 |

## 1. analyze_approaches.py

```bash
cd Experimental_results/2026-12-22/pilot/analysis
python3 analyze_approaches.py \
  --log N=../pilot_N_intent/cone_ffb_intent.jsonl \
  --log V=../pilot_V_intent/cone_ffb_intent.jsonl \
  --log R=../pilot_R_intent/cone_ffb_intent.jsonl \
  --skip-practice 2 --out-csv approaches.csv
```

- **アプローチの分割**: 前進中（`linear_mps > 0.1`）かつ `0 < range_m ≤ 3.0` の検出を、同じ向きのまま
  3.0秒以上の検出ギャップで区切る。コーンが左右のデッドバンド（`|left_m| ≤ 0.05`）の間はスキップ。
  向き（`side`: 左=+1 / 右=−1）は**アプローチ最初の検出**で固定する（コーンを越える際に
  `left_m` の符号が反転しても分割しない）。L字コースでは連続ハザードの間が数秒以上空く前提。
- **アンカー**: 前進中（`linear_mps > 0.1`）で `range_m / linear_mps ≤ 4.0 s` を最初に満たしたフレーム
  （設計§4の幾何アンカー）。アンカーが無いアプローチは `anchor_found=0` として残る。
- **主要指標**: `dyaw_away_1_0 = s × (mean ω [A, A+1.0] − mean ω [A−0.5, A))`、
  `s = −side`（コーンが右なら+1、左なら−1）。**正＝コーンから離れる側**。
  `dyaw_away_0_5`・`dyaw_away_2_0` は感度分析。ωは intent JSONL の `angular_radps`。
  前窓 `[A−0.5, A)` にデータが無い場合は None。
- **回避開始時間** `avoidance_onset_s`: アンカーから、離れる側の `ω > 0.05 rad/s` が
  **3サンプル連続**するまでの時間（最大 `A+2.0 s` まで探索）。無ければ None。
- **即時回避率** `immediate_avoidance`: `avoidance_onset_s ≤ 0.5 s` なら1、それ以外（未検出を含む）は0。
- **危険方向操作** `danger_operation`: `[A, A+1.0 s]` にコーン側の `ω > 0.05 rad/s` が
  3サンプル連続したら1（主要指標と同じ1.0秒窓）。
- **最小横位置** `min_abs_left_m`: アプローチ検出内の `|left_m|` 最小（クリアランスの代理）。
- `any_warning` / `any_confirmed` / `any_published` はアプローチ内の有無（条件遵守の確認用）。
- `--skip-practice 2`: 先頭2アプローチ（練習1周分）を `used=0` にして集計から除外。
  デフォルト2。条件ごとに別のログなので、各 `--log` に同じ値を適用。
- 出力CSVの `summary` は**パイロット用の記述統計**（アプローチを条件内でプールした平均・中央値）。
  本実験では被験者ごとの中央値に集約してから対応のある検定を行う（別途）。

### 注意・前提

- intent JSONL はUIが記録した「新しいフレーム」ごとの行で、時刻は `recorded_at_sec`。
  `range_m`・`left_m`・`linear_mps`・`angular_radps` が None の行（検出なし等）は自動で無視される。
- コーン位置が開始時に2 m前後、`max_range=3.0` を超える場合は `MAX_RANGE_M` を調整。
- 検出が途切れて3秒を超えると1アプローチが複数に分割される。`approaches.csv` の
  `approach_index` とアプローチ数（条件あたり練習込み10: 2×5周）を必ず確認する。
- 接触・壁接触は目視/録画の `trial_notes.csv`（`cone_contact`, `wall_contact`）で記録し、
  本スクリプトでは算出しない。

## 2. lane_deviation.py

```bash
cd Experimental_results/2026-12-22/pilot/analysis
python3 lane_deviation.py --pose ~/odom_20261222_S01_R.csv --turn right \
  --lane-width 1.0 --leg1 2.0 --leg2 2.0 --skip-laps 1 --out-csv lane_S01_R.csv
```

- **座標系**: 各周回の最初のposeを原点・進行方向（区画1）とするレーンフレームに変換。
  レーン中心線は `(0,0) → (leg1,0) → (leg1, ±leg2)`（左折は+y、右折は−y）。
  `--turn` は必須（写真では右折の見込み。実測・配置で確定する）。
- **逸脱**: ロボット中心と中心線の距離が `lane_width/2 − robot_width/2`（1.0 m・0.354 mなら
  **0.323 m**）を超えたら車体端が境界を越えたとみなす。`departed=1`、`outside_distance_m`、
  `outside_time_s`、`max_deviation_m`、`mean_deviation_m` を出力。
- **周回の分割**: 自動では `vx > 0.03 m/s` の前進で開始し、`|vx| > 0.03` または
  `|wz| > 0.05` の継続（1.0秒までギャップ結合、1.5秒未満は除外）。**手押しで戻す動作
  （後退）は周回として数えない**ため、先頭が前進の区間だけを周回とする。
  ただし停止直後に1秒以内に押し戻すと結合される可能性があるため、**検出周回数（練習込みで5、
  本番4）を確認**し、合わない場合は `--lap-times` で明示する:
  `--lap-times "123.4:140.2,155.0:171.8"`（`t_mono` 秒、pose CSVの列）。
- `--skip-laps 1`: 先頭1周（練習）を除外。デフォルト0。
- 実測寸法が暫定値と違う場合は `--lane-width` `--leg1` `--leg2` を実測値に置き換える。
- **限界**: odomは数mで数cmドリフトする。各周回の開始時に操縦者がスタート位置・向きを
  合わせ直す前提で、最初のposeを原点とする。スタート時の向きの置き誤差（数度）は
  2 m先で約0.1 mの横ずれに相当するため、レーン逸脱は「取り直し後の相対的な逸脱」として解釈する。
  車体は直径0.354 mの円として扱う（実際は角があるためやや保守的）。

## 3. summarize_ratings.py

```bash
cd Experimental_results/2026-12-22/pilot/analysis
python3 summarize_ratings.py \
  --ratings forms/rating_S01.csv --ratings forms/rating_S02.csv \
  --preferences forms/preference_S01.csv \
  --out-dir out_S01_S02
```

- **入力**: `forms/rating_template.csv` 形式（被験者×条件で1行）と
  `forms/preference_template.csv` 形式（被験者1行）。UTF-8（BOM可）。
  `--ratings`・`--preferences` は複数回指定可。
- **検証**: 条件は N/V/R、TLXは0〜100、主観3項目は1〜5の整数。`tlx_mean` は6項目から再計算し、
  記入値と0.05超ずれる場合は警告して再計算値を使う。同一（被験者, 条件）の重複はエラー。
- **出力**（`--out-dir` 指定時）:
  - `ratings_summary.csv`: 条件×指標ごとの `n, mean, sd, median, q1, q3, min, max`
    （指標: `tlx_mean`, TLX6項目, `awareness_1to5`, `distance_perception_1to5`, `unpleasantness_1to5`）。
  - `rating_tests.csv`: 指標ごとに **N−R（主要）・N−V・R−V** の対応のあるWilcoxon符号順位検定
    （両側、`zero_method="wilcox"`）。`median_diff`・`mean_diff` は **first − second**
    （例: N−Rが正ならNの方が高い）。`p_holm` は同じ指標の3比較にHolm補正、
    `effect_size_rb` は対応のある順位双列相関（正ならfirst > second）。差が全て0の対は p=None。
  - `preference_summary.csv`: 条件ごとの1位・2位・3位の人数と平均順位（1が最良）。
- scipyが無い環境では検定列がNoneになり、記述統計のみ出力される。
- 本実験（n≈10）では被験者単位の行をそのまま渡す。予備（n=1）では検定は参考にならない。

## 4. 推奨する解析の順序

1. intent JSONL → `analyze_approaches.py` で `approaches.csv`。アプローチ数・アンカー欠損・
   左右の内訳（各条件 右4・左4）を確認。
2. pose CSV → `lane_deviation.py` で周回ごとのレーン逸脱。周回数（練習込み5）を確認。
3. `trial_notes.csv` の接触（コーン・壁）と照合。
4. 評定CSV → `summarize_ratings.py`。
5. 被験者×条件の代表値（Δyaw_awayは中央値）に集約し、N vs R を主要にWilcoxon／McNemar、
   N vs V・R vs V をHolm補正で副次。効果量と95% CI（bootstrap）を併記。
