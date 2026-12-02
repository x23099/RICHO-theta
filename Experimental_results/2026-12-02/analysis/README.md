# 2026-12-02 解析：r05〜r08の予備集計

12/02のベンチ4run（r05〜r08）を、論文用の予備集計としてまとめたもの。
**§9の本実験ではない**。1被験者・非盲検・ベンチの短時間runで、物理トルクは未測定。

## 入力

`~/Downloads`の以下（Git管理外）。

| run | status log | archive |
|---|---|---|
| r05 | `ffb_status_20261202_r05.log` | `ffb_B_constdir_r05_20261202_182345_887.tar.xz` |
| r06 | `ffb_status_20261202_r06.log` | `ffb_B_constdir_r06_20261202_183657_494.tar.xz` |
| r07 | `ffb_status_20261202_r07.log` | `ffb_B_constdir_r07_20261202_183848_941.tar.xz` |
| r08 | `ffb_status_20261202_r08.log` | `ffb_B_constdir_r08_20261202_185430_920.tar.xz` |

## 出力

- `summary.csv` / `summary.json`：runごとの集計
- `timeline_r08.png`：r08のapplied magnitudeとrisk帯（赤=CRITICAL、橙=WARNING）
- `active_by_risk.png`：runごとのrisk別frame数

再生成:

```bash
python3 Experimental_results/2026-12-02/analysis/analyze_runs.py
```

## 方法

- `ffb_status`のYAMLブロックを解析し、`output_active=true`のframeを集計。
- archiveから`detections.csv`を一時展開し、risk/active/requested/direction/corridorを集計。
- `box_x_median`などは`detections.csv`の中央値。`speed_median`は`odom_linear_mps`。
- `segment_*`はstatusのactive区間。`segment_max_s`は最長区間。

## 結果（要約）

| run | applied | autocenter | active | WARNING | CRITICAL | HOLD | corridor in | fault | 体感 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| r05 | 0.15 | 0 | 424 | 340 | 84 | 0 | 461 | 0 | 感じる |
| r06 | 0.20 | 0 | 436 | 27 | 411 | 0 | 427 | 0 | 少し弱い |
| r07 | 0.25 | 0 | 200 | 45 | 157 | 0 | 205 | 0 | ちょうどよい |
| r08 | 0.25 | 15 | 501 | 57 | 427 | 18 | 482 | 0 | ちょうどよい |

- 全runで箱は左（x中央値 −0.17 m）、`direction=-1`、`pattern=1`が主。
- `fault`は全run 0。
- `applied`は`max_magnitude`でクリップされる。requestedはWARNING 0.25/CRITICAL 0.4。
- r08の`applied`に0.15が1 frame、`pattern`に2/3が混ざるのは、WARNING_HOLDと末尾のUNKNOWN pulse。

## 注意

- **frame数は試行数ではない**。30Hzの連続frameを数えている。試行数はsegment数（r05 9、r06 7、r07 2、r08 14）。
- 1被験者・非盲検。強度の評定は主観で、物理トルク・JNDは未測定。
- ベンチは車輪を浮かせた静的試験が中心。接地走行の知覚ではない。
- 0.05のフィールド上限は未検証。0.25はベンチ専用。
- 本集計は§9の実験設計（FFBなし／大きさのみ／大きさ＋勾配、危険方向への操作率、NASA-TLX）の下地であり、効果量の推定には使わない。
