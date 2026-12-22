# 実験計画書（申請用）— 2026-12-22 作成

卒業研究の実験許可申請用の計画書と説明文・同意書（案）。内容は
[EXPERIMENT_DESIGN.md](../../2026-12-11/EXPERIMENT_DESIGN.md)（2026-12-22版）に基づく。

| ファイル | 内容 |
|---|---|
| `EXPERIMENT_PLAN_JA.md` / `.pdf` | **実験計画書 本体**（A4・10ページ）。背景・仮説、参加者、条件N/V/R、装置、L字コース、手順、評価項目、解析、安全、倫理、限界、参考文献 |
| `CONSENT_FORM_JA.md` / `.pdf` | 別紙1: 実験参加のご案内と同意書（案）（A4・3ページ） |
| `course_layout.png` | L字コースの上面図（計画書 §5 に埋め込み） |
| `make_course_layout.py` | コース図の生成スクリプト（再現用） |
| `plan_print.css` | PDF生成用の印刷CSS |

## 提出前に記入する項目（【 】）

- 申請者氏名・学籍番号、所属（学部・学科・研究室）、指導教員氏名、実験責任者氏名
- 実験期間、実験場所
- 謝礼の有無（計画書 §2・同意書 §6）
- データの保存期間（計画書 §10・同意書 §5。所属の規定に合わせる）
- 連絡先（同意書: メールアドレス・電話番号・研究室）
- 倫理審査の申請様式が所属で決まっている場合は、その様式へ内容を転記する

## 提出前に確定・確認する事項（本文に注記済みの暫定項目）

1. **Vの強度**: `MAG=0.20` は1名の予備評定による第一候補（代替0.25）。予備実験で確認して本実験前に確定する。
2. **コースの実寸法**: 壁設置時に実測して記録し、計画書の表と図の「暫定」を実測値に更新する（レーン幅、区画長、コーン位置、壁高さ）。
3. **旋回方向**: 図・本文は「90°右折」としている。実配置が左折なら図と本文を修正する。
4. **コースの直接視認**: 計画書 §5.3 は「被験者はモニタのカメラ映像のみを見て操作し、コースは直接見えない配置」としている。実施環境で直接見えない配置が取れるか確認し、取れない場合は現状に合わせて修正する（または遮蔽を用意する）。
5. **予備実験の扱い**: 予備1名は本解析に含めない。予備も倫理審査・同意の対象であることを確認する。
6. **参加者募集方法・謝礼・データ保存期間**: 所属の規定に合わせて確定する。
7. **倫理審査の書式**: 所属の様式がWord等の場合は `pandoc EXPERIMENT_PLAN_JA.md -o plan.docx` で変換して編集できる（表・図は変換後にレイアウトを確認すること）。

## 再生成コマンド

```bash
cd Experimental_results/2026-12-22/experiment_plan
# コース図
python3 make_course_layout.py

# 計画書PDF（A4）
pandoc EXPERIMENT_PLAN_JA.md -s --self-contained --css=plan_print.css \
  --metadata pagetitle="実験計画書" -o /tmp/plan.html
google-chrome --headless --no-sandbox --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$PWD/EXPERIMENT_PLAN_JA.pdf" file:///tmp/plan.html

# 同意書PDF（A4）
pandoc CONSENT_FORM_JA.md -s --self-contained --css=plan_print.css \
  --metadata pagetitle="実験参加のご案内と同意書" -o /tmp/consent.html
google-chrome --headless --no-sandbox --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$PWD/CONSENT_FORM_JA.pdf" file:///tmp/consent.html
```

## 設計書との同期

計画書の条件・指標・コース・安全の記述は `EXPERIMENT_DESIGN.md` を正とする。
設計を変更した場合は、`EXPERIMENT_DESIGN.md`、`EXPERIMENT_PLAN_JA.md`、`CONSENT_FORM_JA.md` の3つを同時に更新し、PDFを再生成する。
