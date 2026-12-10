# 実例5　独立検算の実行手順

Linux、GNU coreutils、Python 3.10 以上、SymPy 1.14.0 を用いる。別系統の読取りは有理数の符号付き多項式剰余列を標準ライブラリで計算する。代数恒等式の照合には両系で SymPy を使う。

## 事前照合

正の束の固定・監査、本束の監査、実行を別途許可する Judge の記録の対象 commit と SHA-256 を照合する。例外線を除く提案範囲は PLAN.md と DERIVATION.md に記した。研究 PC で先の束が走っている場合は終了と登録を待つ。この束だけを空の作業ディレクトリに展開する。

```sh
set -eu
sha256sum -c bh-shadow-check.tar.gz.sha256
tar -xzf bh-shadow-check.tar.gz
cd bh-shadow-check
sha256sum --quiet -c SHA256SUMS.txt
sha256sum --quiet -c FROZEN.sha256
python3 -c 'import sympy; assert sympy.__version__=="1.14.0"'
env --default-signal=INT python3 -B synthetic.py ../shadow_synthetic.json
cmp synthetic_results.json ../shadow_synthetic.json
env --default-signal=INT python3 -B entry.py verify
```

verify は保存した8点の原票だけを読み直す。入口は再測定しない。前提不成立、または保存した入口が STOP なら、状態を登録してそこで止める。

## 承認後に各系一回

BH_SHADOW_EXECUTION_APPROVAL には本計算の実行を許可する Judge 記録の40桁の commit を設定する。solver の終了を確認してから reader を起動する。出力ディレクトリは新しいものを用いる。

```sh
env --default-signal=INT python3 -B solver.py ../shadow_solver --execution-approval "${BH_SHADOW_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B reader.py ../shadow_solver ../shadow_reader
```

両方のコマンドの標準出力・標準エラー・終了コードを別々に保存する。solver が未完でも台帳と result.json があれば reader に渡す。失敗・中断でも、途中の JSONL と作成済みの全ファイルを残す。再試行はしない。前提確認、人工試験、実行承認、束と各結果ファイルの SHA-256、機種・OS・Python・SymPy・実行時刻を併せて採録する。本番終了の期待は COVERED / VERIFIED。証拠の格は DIAGNOSTIC_ONLY。
