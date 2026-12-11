# RUN_PC — 研究 PC での実行手順

- 前提：Python 3.10 以降、標準ライブラリ＋mpmath＋NumPy のみ。新しいパッケージは入れない。
- 本番（N=4 / N=6 の全域計算）は、監査と Judge の承認の後に一度だけ流す。
- 各段の出力は `runs/` 以下に残す。途中で止まっても台帳（ledger.jsonl）が読める。
- 起動の形はすべて `env --default-signal=INT python3 -B …` とする。

## 順番

```sh
cd <この束のディレクトリ>
mkdir -p runs

# 1. 人工の試し（失敗したら本番に進まない）
env --default-signal=INT python3 -B artificial_tests.py 2>&1 | tee runs/artificial_tests.log

# 2. 入口の確認（決めた数点、一度だけ。失敗したら本番に進まない）
env --default-signal=INT python3 -B entrance_check.py 2>&1 | tee runs/entrance_check.log

# 3. 本番 N=4（答え合わせ）：solver → reader → 同定
env --default-signal=INT python3 -B solver.py --n 4 --outdir runs/n4_solver
env --default-signal=INT python3 -B reader.py --n 4 --outdir runs/n4_reader
env --default-signal=INT python3 -B identify.py --n 4 \
    --solver runs/n4_solver/result.json --reader runs/n4_reader/result.json \
    --out runs/n4_identification.json

# 4. 本番 N=6（本題）：solver → reader → 同定
env --default-signal=INT python3 -B solver.py --n 6 --outdir runs/n6_solver
env --default-signal=INT python3 -B reader.py --n 6 --outdir runs/n6_reader
env --default-signal=INT python3 -B identify.py --n 6 \
    --solver runs/n6_solver/result.json --reader runs/n6_reader/result.json \
    --out runs/n6_identification.json
```

## 終了状態の読み方

- solver / reader の終了コード 0：全域を覆った。3：上限到達（未決箱が result.json に残る）。
- 同定結果は `runs/n*_identification.json`。読み方は PLAN.md §7。
- 誤りが出て直すときは、直す前の版を残し、何を見て直したかを書く。
  直した後は人工の試しから流し直す。本番の再実行は Judge の承認を要する。
