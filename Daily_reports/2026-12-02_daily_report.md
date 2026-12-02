# 2026-12-02 日報：定常力が実機で動作、0.25 + autocenter 15で確定

## 1. 到達点

1. **12/01に特定した`direction=0x4000`をbackendへ適用し、定常力が実機で動いた**。`direction=0`ではG923に定常力が出ない。`0x4000`で出る。
2. **0.15で知覚**。箱が左のとき、ハンドルは**右（障害物と逆）へ引かれる**。計画書§5.2の「抵抗型」どおり。
3. **0.20は少し弱い、0.25が適正**。0.25で「ちょうどよい」。
4. **autocenter 0ではセンターリングが消える**。曲がった状態で手を離しても戻らない。**autocenter 15で戻る**。0.25 + autocenter 15で、強さもセンターリングも問題なし。
5. **0.25 + autocenter 15がベンチの確定値**。0.30は計画書§7の絶対上限0.25を超えるため、今回は不要と判断。
6. **フィールド安全設計（120ms + 50ms）は次回**。今回は`effect_duration_ms=5000`と`_last_key`で動いている。

## 2. 作業条件・Git状態

- 作業日は2026-12-02。学校でカメラ・Kobuki・G923を使用。
- カメラPC：`matunuc-NUC13ANHi5:~/theta_ws`、`bird_eye`＋relay、B config（`side_direction`）、`continuous`。
- ハンコンPC：`hsr-Alienware-m16-R2:~/yopi_ws`、`collision_ffb_node` hardware、`max_magnitude=0.15/0.20/0.25`、`autocenter=0/15`。
- 駆動：`kobuki_launch_no_ffb.py`（ローカルlaunch、`ffb_follow`なし）。
- Git：前日commit`837da97`（1201v2）。本日分の日報・代表資料・HANDOFFをcommit/pushする。archiveは`~/Downloads`、Git管理外。

## 3. 実施内容

### 3.1 backendの`0x4000`修正

- 12/01の調査で、`build_constant_effect`の`ff.Effect(..., 0, ...)`が原因と特定。
- **`direction=0x4000`**へ変更。`build_periodic_effect`は元から`0x4000`で、振動が効いていた理由も説明できる。
- パッチを二重適用して`0x4000x4000`になる事故があったが、修正して再ビルド。

### 3.2 実機run

- **r05（0.15、autocenter 0）**：`applied=0.15`、active 424、`pattern=1`、`direction=-1`、fault 0。箱は左（x −0.17）。ハンドルは**右へ引かれる**。初成功。
- **r06（0.20、autocenter 0）**：`applied=0.20`、active 436、fault 0。**少し弱い**。
- **r07（0.25、autocenter 0）**：`applied=0.25`、active 200、fault 0。**ちょうどよい**。
- **r08（0.25、autocenter 15）**：`applied=0.25`、active 501、fault 0。**強さ良好、CLEAR時のセンターリング復活**。

### 3.3 センターリング

- autocenter 0では、曲がった状態で手を離してもその場で止まる。
- ノードを起動し直しても、同じ`autocenter:=0`なら戻らない。
- **`autocenter:=15`**で、CLEAR時にセンターへ戻る。0.25の定常力と15のautocenterは共存し、強さも問題なし。
- 箱が経路にあって定常力が効いている間は、力がハンドルを保持するので戻らない。戻るのはCLEAR時。

### 3.4 ログ確認

- 全runで`fault=false`。12/01の`unknown_receiver_token`は再発していない。
- カメラ側は`side_direction`、`continuous`、`direction=-1`、corridor内。
- r08はWARNING_HOLD/pattern 2、末尾にUNKNOWN pulse 0.15が1 frameあるが、主区間は`pattern=1`。

## 4. 定量結果

### 4.1 実機run

| run | applied | autocenter | pattern | direction | active | fault | 箱x中央値 | 体感 |
|---|---:|---:|---|---|---:|---:|---:|---|
| r05 | 0.15 | 0 | 1 | -1 | 424 | 0 | −0.17（左） | 感じる。右へ引く |
| r06 | 0.20 | 0 | 1 | -1 | 436 | 0 | −0.17（左） | 少し弱い |
| r07 | 0.25 | 0 | 1 | -1 | 200 | 0 | −0.17（左） | ちょうどよい |
| r08 | 0.25 | 15 | 1 | -1 | 501 | 0 | −0.17（左） | ちょうどよい。センター戻る |

### 4.2 カメラ側

- 全runで`side_direction`、`continuous`、`collision_ffb_direction=-1`。
- r05：CRITICAL 84、WARNING 340、corridor 461/1323。
- r06：CRITICAL 411、WARNING 27、corridor 427/1017。
- r07：CRITICAL 157、WARNING 45、corridor 205/470。
- r08：CRITICAL 427、WARNING 57、WARNING_HOLD 18、corridor 482/1395。

### 4.3 level

- `FF_MAGNITUDE_MAX=0x7FFF`。0.15→4915、0.20→6553、0.25→8191。
- `applied_magnitude`は正規化値。statusの値は実levelではない。

## 5. 判断

1. **G923の定常力は`direction=0x4000`で動く**。`0`では動かない。
2. **`direction=-1` = 左切りを重くする（右向きトルク）**。`constant_direction_sign=+1`で確定。計画書§5.2の符号規約どおり。
3. **0.25 + autocenter 15がベンチの確定値**。0.20は少し弱い。
4. **0.30は計画書の絶対上限0.25を超える**ため、0.25が適正な今回は不要。上げるなら計画書の改訂と安全レビューが必要。
5. **フィールドの`max_magnitude=0.05`は不変**。0.25はベンチ専用。
6. センターリングには`autocenter=15`が必要。0では戻らない。
7. 今回は5000msと`_last_key`で動いている。フィールド安全設計（120ms + 50ms）は次回。

## 6. 未実施・課題

- **フィールド安全設計**：`effect_duration_ms=120`、`_last_key`抑制を外す、0.05で動作確認。
- **120ms/50msの再検証**：0x4000修正後、50Hz再uploadでも動くか。動けば計画書どおりに戻せる。
- **計画書の更新**：`Effect.direction=0`の訂正、符号確定、0.25/autocenter 15、120ms/50msの再検討。
- **`ffb_follow`のbump効果**：`make_bump_constant_effect`も`direction=0`。同じ修正が必要か確認。
- **0.30**：計画書の絶対上限0.25を超える。0.25で適正なので今回は未実施。
- **接地走行**：今回は車輪を浮かせた静的試験が中心。接地での知覚は限定的。
- **大きさ変調**：計画書§5.1の`base × (1 ± k·ĝ)`、k=0.6は未実装。
- **§9の実験設計**：FFBなし／大きさのみ／大きさ＋勾配の比較は未実施。

## 7. 次回（2026-12-03）

1. `effect_duration_ms=120`、`_last_key`抑制を外す、**0.05**で動作確認。
2. 動けば120ms/50msに戻す。動かなければdurationを500ms程度にし、watchdog 0.1sとセットで安全設計を更新。
3. 計画書に2026-12-02追記。
4. `ffb_follow`のbump効果を確認。
5. 問題なければ、計画書§9の実験設計へ。

## 8. 測定と推測の区別

**測定**

- 実機runの`applied_magnitude`/`pattern`/`direction`/`active`/`fault`（statusログ）。
- カメラ側のrisk/active/requested/direction/corridor/box x（detections.csv）。
- 0.15/0.20/0.25の体感、autocenter 0/15のセンターリング。
- `FF_MAGNITUDE_MAX=0x7FFF`、level変換。

**推測・未確認**

- `direction=0x4000`がG923の定常力に必須という判断は、raw testと実機runから。他のG923個体・ファームウェアでは未確認。
- 0.25が「適正」という判断は1被験者・非盲検。物理トルクは未測定。
- 120ms/50msで動くかは未確認。`_last_key`が必要かどうかも未確定。
- `ffb_follow`のbumpが効いていないかは未確認。
- 接地走行の知覚、長時間の疲労、残留力は未確認。

## 9. 成果物

- [2026-12-02 実験索引](../Experimental_results/2026-12-02/README.md)
- [代表資料](../Experimental_results/2026-12-02/report_assets/README.md)
  - [r05_summary.json](../Experimental_results/2026-12-02/report_assets/r05_summary.json)
  - [r06_summary.json](../Experimental_results/2026-12-02/report_assets/r06_summary.json)
  - [r07_summary.json](../Experimental_results/2026-12-02/report_assets/r07_summary.json)
  - [r08_summary.json](../Experimental_results/2026-12-02/report_assets/r08_summary.json)
- [12/02 評定CSV](../Experimental_results/2026-12-02/record_2026-12-02.csv)
- [12/01 日報](2026-12-01_daily_report.md)
- 元archive（Git管理外）：`~/Downloads/ffb_B_constdir_r05〜r08_20261202_*.tar.xz`、`ffb_status_20261202_r05〜r08.log`
