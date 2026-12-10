# 制限五体問題　検算の束を読み直す手順

Linux、GNU coreutils（env、sha256sum）、Python 3.10 以降、SymPy 1.14.0。入口で使った実際の版は entry_results/identity.json に記録する。研究 PC は chat の監査、正の束の固定と監査、Judge の別の実行承認を待つ。各系一回、一度に一束。三角形の一辺は裁定の座標で 1 である。

## 同一性と人工試験・入口原票の照合

空のディレクトリで、配布の tar.gz と同名の .sha256 を並べて実行する。照合に失敗したら原票を保存する。

```sh
sha256sum -c five-body-check.tar.gz.sha256
tar xzf five-body-check.tar.gz
cd five-body-check
sha256sum --quiet -c SHA256SUMS.txt
sha256sum --quiet -c FROZEN.sha256
env --default-signal=INT python3 -B synthetic.py ../five_synthetic.json
cmp synthetic_results.json ../five_synthetic.json
env --default-signal=INT python3 -B entry.py verify
```

入口の verify は既に保存された原票で判定を復元する。measure と worker は事前登録時の一回の測定に用いた。以後の監査・研究 PC は verify を使う。FROZEN.sha256 は入口に先立つ計画・コード・人工記録の同一性を固定し、SHA256SUMS.txt は入口原票、報告と FROZEN.sha256 を含むアーカイブの全ファイル（自己を除く）を照合する。

## 研究 PC での本番

Dig が別途発行された Judge の実行承認の40桁 commit を FIVE_BODY_EXECUTION_APPROVAL に設定する。新しい出力先を用い、solver、reader の順に一回ずつ起動する。reader は solver の未決の記録も読み取れる。各終了コードを記録し、途中停止を含めて台帳と結果を保存する。

```sh
env --default-signal=INT python3 -B solver.py ../five_solver --execution-approval "${FIVE_BODY_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B reader.py ../five_solver ../five_reader
```

各出力先の identity.json、ledger.jsonl、result.json とそれぞれの SHA-256 を保管する。出力先の上書き・再試行はしない。BUDGET／UNRESOLVED／UNCONFIRMED の理由と位置は result.json の failures または生の ledger.jsonl に残る。中断時は台帳の最後の完了行を確認する。いずれも DIAGNOSTIC_ONLY。

## 台帳の読み方

global の各 J で equation は消去多項式と共通根・共役の判定係数、candidate は採否と根の有理包囲を持つ。reader の descartes は自分が訪問した箱の符号変化数。両系が出力する v は同じ増加座標、reader の native と w は逆向きの座標。task_result は採用した根とパラメータの葉を結ぶ。positive_vertices_by_increasing_beta は正の停留高さを昇順に並べる。beta_rank の 0 は β=0、正の偶数はその順位の停留高さとの等号、奇数はその間の開区間（最後は上に無限）。各葉の arcs、vertices は根の出所。区間名 J0–J3 は DERIVATION.md の符号付き軸の順で、非中心根は一つにつき軌道3点、μ=1 の中心は1点。固定 μ は独立の task に保存する。全域の結果と各点の結果が互いに整合するかも検査する。
