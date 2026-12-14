# 2026-12-14 代表資料

当日の定量結果のうち、再集計できるCSV 3点。生映像・raw logはGit管理外（下記）。

| ファイル | 内容 | 出典 |
|---|---|---|
| `pilot_r01_trials.csv` | 青箱N/M/Bパイロット6試行の幾何・Δyaw・FFB intent | `ffb_N_pilot01_20261214_164542_023.tar.xz`、`ffb_M_pilot01_20261214_165420_251.tar.xz`、`ffb_B_pilot01_20261214_165759_052.tar.xz`の`detections.csv` |
| `pilot_r01_ratings.csv` | 主観評定（不快感・距離感） | 操縦者1名の口頭評定（同日記録） |
| `ffb_status_summary_20261214.csv` | 6runのapplied・区間・fault | `~/Downloads/ffb_status_20261214_*.log`（adapterの`/collision/ffb_status`） |

## 再現

試行CSVは次のコマンドで再生成できる（tarを展開したディレクトリを指定）。

```bash
python3 Experimental_results/2026-12-14/summarize_pilot.py \
  --run N=<展開先>/ffb_N_pilot01_20261214_164542_023 \
  --run M=<展開先>/ffb_M_pilot01_20261214_165420_251 \
  --run B=<展開先>/ffb_B_pilot01_20261214_165759_052 \
  --status M=<ffb_status_20261214_NMB_M.log> \
  --status B=<ffb_status_20261214_NMB_B.log> \
  --csv /tmp/pilot_trials.csv
```

statusサマリは`/collision/ffb_status`のYAMLブロックを集計したもの（`active_frames`、連続区間、`fault`）。

## 画像を置いていない理由

- 生映像（`raw.avi`/`bev.avi`/`detection.avi`、合計約750 MB）は`~/Downloads`にあり、Git管理外。
- 受信UIの画面は会話への貼り付けのみで、ファイルとして保存していない。
- 無関係な画像を生成せず、定量CSVを代表資料とする。
