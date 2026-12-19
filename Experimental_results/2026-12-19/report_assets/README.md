# 2026-12-19 代表資料

コーン通過課題のセルフパイロット（N vs B）と方向ゲート修正の日。

| ファイル | 内容 | 出典 |
|---|---|---|
| `selftrial_dyaw_20261219.png` | 新ゲート再生アンカーでのΔyaw（1.0/2.0 s）とよけ開始（同条件: N r04、B r05/r06） | `../selftrial_trials_20261219.csv` から `../make_selftrial_figure.py` で生成 |
| `selftrial_trials_20261219.csv` | 試行ごとの`\|left\|`最小・確定数・Δyaw・よけ開始 | `cone_intent_live_r01`〜`r06` を `../summarize_selftrial.py` で集計 |
| `cone_ffb_status_summary_20261219.csv` | adapter側status集計（r02・r06。r05は空） | `ffb_status_20261219_selfpilot*.log` |

## 再現

```bash
python3 Experimental_results/2026-12-19/summarize_selftrial.py \
  --log r01=<展開先>/cone_intent_live_r01 --log r02=<展開先>/cone_intent_live_r02 \
  --log r03=<展開先>/cone_intent_live_r03 --log r04=<展開先>/cone_intent_live_r04 \
  --log r05=<展開先>/cone_intent_live_r05 --log r06=<展開先>/cone_intent_live_r06 \
  --trials-csv /tmp/trials.csv --intent-summary-csv /tmp/intent_summary.csv
python3 Experimental_results/2026-12-19/make_selftrial_figure.py
```

（図スクリプトは同日フォルダの`selftrial_trials_20261219.csv`を読む。CSVを更新したら再実行）

## 生データ

- intent/motionログ（`cone_intent_live_r01..r06_20261219.tar.xz`、`cone_motion_live_r01..r06_20261219.tar.xz`）と
  statusログ3本は`~/Downloads`（Git管理外）。
- 修正`323bae4`の前に記録したNのログは旧ゲートの`confirmed`だが、解析では全ログを新コードで再生している。
- 画像はグラフのみ。画面録画は今日は撮っていない。
