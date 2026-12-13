# 実験数学 2-1（2 自由度のトラス）検算の束

候補なしの独立検算。事前登録は `PLAN.md`、定数は `PLAN_INPUTS.json`。
結論の言い方は「前提つきの区間演算の診断」。証明ではない。

## 中身

- `PLAN.md` — 事前登録（原型の開示を含む）
- `PLAN_INPUTS.json` — 定数・上限
- `solver.py` — 実装 1（直交座標・最長辺二分）
- `reader.py` — 実装 2（尺度変換座標 (u,v)=(2x,y/2)・寄与二分）
- `entrance_check.py` / `entrance_result.json` — 入口確認（荷重 0 の山形、実行済み・合格）
- `artificial_tests.py` / `ARTIFICIAL_TESTS.json` — 人工の試し（実行済み・全合格）
- `compare.py` — 区画ごとの照合と地図（SVG）
- `DISCLOSURE.md` — 数をすでに知っていたかどうかの申告
- `ESTIMATE.md` — 判定回数・時間・メモリの見積もり

## 本番（研究 PC、監査と Judge の承認後に一度だけ）

メモリ上限を実行環境で決めてから走らせる（例：`ulimit -v 25165824`、約 24 GiB）。
実装は塊処理で、通常の使用量は 1 GiB 未満の見込み。

```sh
python3 solver.py --case 1 --out solver_case1.jsonl
python3 solver.py --case 2 --out solver_case2.jsonl
python3 reader.py --case 1 --out reader_case1.jsonl
python3 reader.py --case 2 --out reader_case2.jsonl
python3 compare.py solver_case1.jsonl reader_case1.jsonl map_case1.svg
python3 compare.py solver_case2.jsonl reader_case2.jsonl map_case2.svg
```

出力は区画ごとの JSON Lines（結論・k・判定回数・認定箱・未決理由）と
`.summary.json`。二実装の食い違いは `compare.py` が記録する。解消はしない。

監査で単一区画を再実行する場合は `--cells i,j` を使う（決定的）。
入口確認は実行済み。再実行しない（失敗した場合も Judge の承認なしに再実行しない）。

依存：Python 3 + numpy のみ。
