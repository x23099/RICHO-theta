# 2026-12-16 代表資料

コーンFFBのpublish経路を実機（ベンチ・フィールド）で確認した日の資料。

| ファイル | 内容 | 出典 |
|---|---|---|
| `cone_ffb_status_summary_20261216.csv` | ベンチ・フィールドのstatus集計 | `ffb_status_20261216_cone.log`、`ffb_status_20261216_cone_field.log`（adapterの`/collision/ffb_status`） |
| `bench_right_critical_screen.png` | ベンチ、右コーンで`pub=0.40 dir=+1 CRITICAL CONFIRMED`（range 0.662 m） | `Screencast from 2026年12月16日 17時26分59秒.webm`の約50秒時点 |
| `field_right_warning_screen.png` | フィールド、右コーンで`pub=0.25 dir=+1 WARNING CONFIRMED`（range 0.706 m） | `Screencast from 2026年12月16日 17時55分17秒.webm`の約4秒時点 |
| `field_left_warning_screen.png` | フィールド、左コーンで`pub=0.25 dir=-1 WARNING CONFIRMED`（range 0.883 m） | 同上の約78秒時点 |

## 画像の扱い

- 受信UIのスクリーンキャストからffmpegで1フレームを抽出したPNG（1920x1200、元解像度のまま）。
  注釈・合成・切り抜き・リサイズ・色補正はしていない。
- 画面内のカメラ映像は受信UIが表示しているフロントビューであり、生カメラ録画ではない。
- UIの`pub=`はpublisherの**要求値**。CRITICALの0.40はadapterの上限で実機`applied 0.25`になる（statusで確認）。

## 再現

セグメント一覧は `cone_ffb_segments_20261216.csv`（[親フォルダ](../cone_ffb_segments_20261216.csv)）。
どちらも次のコマンドで再生成できる（ログはGit管理外）。

```bash
python3 Experimental_results/2026-12-16/summarize_cone_status.py \
  --log bench=ffb_status_20261216_cone.log \
  --log field=ffb_status_20261216_cone_field.log \
  --summary-csv /tmp/summary.csv --segments-csv /tmp/segments.csv
```

## 生データの場所

- スクリーンキャスト3本（17:26:59 ベンチ、17:49:22 `ambiguous_front_cones`で無出力、17:55:17 フィールド）と
  statusログ2本は`~/Downloads`にあり、Git管理外。
- 受信UIのintent JSONLとsummaryはハンコンPCの
  `~/yopi_ws/RICHO-theta/recordings/2026-12-16/cone_intent_live_r01`と`_r02`にある（Git管理外）。
