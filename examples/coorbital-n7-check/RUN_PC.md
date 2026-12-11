# RUN_PC — 研究 PC での実行手順（N=7 検算の束）

Python 3.10 以降、mpmath、NumPy のみ。起動用スクリプトの名前は
Python 標準のモジュール名とぶつけないこと。

順番（人工の試しと入口は一度だけ。本番は監査と Judge の承認の後に一度だけ）：

```sh
mkdir -p runs
env --default-signal=INT python3 -B artificial_tests.py 2>&1 | tee runs/artificial.log
env --default-signal=INT python3 -B entrance_check.py 2>&1 | tee runs/entrance.log

env --default-signal=INT python3 -B solver.py --n 7 --cap 20000000 --outdir runs/n7_solver
env --default-signal=INT python3 -B reader.py --n 7 --cap 20000000 --outdir runs/n7_reader
env --default-signal=INT python3 -B identify.py --n 7 \
    --solver runs/n7_solver/result.json --reader runs/n7_reader/result.json \
    --out runs/n7_identification.json
```

各段の台帳（ledger.jsonl）・結果（result.json）・終了状態はファイルに残る。
途中で止まっても台帳は読める。上限（判定 20,000,000）に届いた場合は
終了コード3で、未決の箱が result.json に残る。その数と体積割合を報告する。

## 追記（2026-12-12、identify の入力形式の直し）

identify は `PLAN_INPUTS_v2.json` を使って一度だけ流す。
solver と reader は流し直さない。

```sh
env --default-signal=INT python3 -B identify.py --n 7 --inputs PLAN_INPUTS_v2.json \
    --solver runs/n7_solver/result.json --reader runs/n7_reader/result.json \
    --out runs/n7_identification.json
```
