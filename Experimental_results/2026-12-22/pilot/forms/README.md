# 評定フォーム・テンプレート（2026-12-22版）

手順は [../PILOT_RUNBOOK.md](../PILOT_RUNBOOK.md)。印刷して使う場合は`*_ja.md`、集計はCSVテンプレートを使う。

| ファイル | 用途 |
|---|---|
| `nasa_tlx_ja.md` | NASA-TLX（Raw TLX、6項目0〜100、平均）の説明 |
| `rating_sheet_ja.md` | 条件ごとの記入用紙（NASA-TLX＋気づき・距離感・不快感1〜5＋コメント） |
| `preference_sheet_ja.md` | 全条件終了後の選好・印象・自由記述 |
| `rating_template.csv` | 評定の集計テンプレート（被験者×条件で1行） |
| `preference_template.csv` | 選好の集計テンプレート（被験者1行） |
| `trial_notes_template.csv` | 試行ノート（1ハザード1行） |
| `condition_orders.csv` | 条件順の6パターン（被験者に割当） |

## rating_template.csv の列

| 列 | 内容 |
|---|---|
| `subject_id` | 被験者ID（例: S01） |
| `date` | 実施日（例: 2026-12-22） |
| `condition` | N / V / R |
| `condition_order` | 条件順の番号（`condition_orders.csv`の`order_id`） |
| `block_number` | その被験者での何番目の条件か（1〜3） |
| `tlx_mental` 〜 `tlx_frustration` | NASA-TLX 6項目（0〜100） |
| `tlx_mean` | 6項目の平均（0〜100） |
| `awareness_1to5` | 気づきやすさ（1=分からない〜5=はっきり分かる） |
| `distance_perception_1to5` | 距離感の把握性（1=分からない〜5=正確に分かる） |
| `unpleasantness_1to5` | 不快感（1=全く不快でない〜5=非常に不快） |
| `comment` | 自由記述 |

記入例:
```csv
S01,2026-12-22,R,1,1,40,20,30,15,35,25,27.5,4,4,2,"抵抗がわかりやすい"
```

**注意**: NASA-TLXの「達成度（performance）」は **0=完璧にできた、100=失敗**（高いほど悪い）。平均は単純平均（Raw TLX）。

## trial_notes_template.csv の列

| 列 | 内容 |
|---|---|
| `subject_id`, `date`, `condition` | 同上 |
| `lap` | 周回番号（1〜4。練習は書かない） |
| `hazard` | 1=区画1（黄色・右）、2=区画2（赤・左） |
| `intervention` | 実験者が介入・制止したら1、なければ0 |
| `cone_contact` | コーンに接触したら1、なければ0（クリアランス≤0または目視） |
| `wall_contact` | 仕切り・レーン境界（壁）に接触したら1、なければ0（目視・録画） |
| `note` | 警告の出方、よけ方、違和感など |

## preference_template.csv の列

`subject_id, date, rank1_condition, rank2_condition, rank3_condition, reason_rank1, reason_rank3, liked_wanted_note`

## 条件順

`condition_orders.csv`（N/V/Rの6順）。被験者ごとに事前に割り当てる（例: S01→order 1、S02→order 2…）。
