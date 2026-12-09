# Dig 用　実例3・独立検算の実行手順

Linux、GNU coreutils（env --default-signal と sha256sum）、Python 3.10 以上、SymPy 1.14.0 を用いる。入口で使用した版・CPU は entry_results/identity.json にある。台帳の有理数は十進浮動小数で置き換えない。

## 束と前提の照合

正の束の固定と chat の監査の後、Judge がこの束について研究 PC での実行を別に承認する。承認記録の commit と対象の archive SHA-256 を照合し、Dig が記録する。PLAN_INPUTS.json の承認名は事前登録のもの。実行時には実行を承認した記録の commit を用いる。

成果 commit の examples/lens-image-count/ から、次の二ファイルを同じ空のディレクトリに取り出す。新しい作業場所で展開する。

```sh
sha256sum -c lens-image-count-check.tar.gz.sha256
tar -xzf lens-image-count-check.tar.gz
cd lens-image-count-check
sha256sum --quiet -c SHA256SUMS.txt
sha256sum --quiet -c FROZEN.sha256
python3 -c 'import sys,sympy; print(sys.version); print(sympy.__version__); assert sympy.__version__=="1.14.0"'
env --default-signal=INT python3 -B synthetic.py --out ../synthetic_pc.json
cmp synthetic_results.json ../synthetic_pc.json
env --default-signal=INT python3 -B entry.py verify entry_results
```

入口は事前登録で一度測定済み。verify は保存した7点の原票から合否と時間見積もりを再計算する。入口が STOP、または前提照合のどれかが失敗した時は、そこで止めてログと終了状態を保存する。

## 本計算

Dig がシェル変数 LENS_EXECUTION_APPROVAL に上の実行承認 commit の40桁を設定し、展開先から実行する。親ディレクトリに lens_solver と lens_reader がまだ存在しないことを確認する。それぞれ1回。コマンドの出力と終了コードを実行記録に残す。

```sh
env --default-signal=INT python3 -B solver.py ../lens_solver --execution-approval "${LENS_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B reader.py ../lens_solver ../lens_reader
```

solver の停止・未決でも、生成済みの台帳と result.json があれば reader にそのまま渡す。reader は元台帳が不完全なら UNCONFIRMED を記録する。SIGINT による中断は INTERRUPTED と、書き終えた行を保つ。外部強制終了などで result.json が無いときも、停止位置までの証拠を残す。測り直しや上限の引上げは行わない。

## 登録するもの

承認 commit、成果 commit、束の SHA-256、OS／CPU／Python／SymPy、開始終了時刻、全コマンドの終了コードと出力を記録する。synthetic_pc.json と、両実行ディレクトリの全ファイル（生の JSONL、結果 JSON、生成された identity.json）を結果枝に保存し、それぞれの SHA-256 を付す。期待する終了状態は solver が COVERED、reader が VERIFIED。その他の状態もそのまま登録する。判定回数・追加二分・深さ・失敗位置は要約 JSON から、各区間、境界判定、像数は対応する台帳の原行から照合できる。証拠の格は DIAGNOSTIC_ONLY。
