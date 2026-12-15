# 実験数学 4-3　段のある量子井戸の束縛状態数

Astra 正の束。GeoEnclosure 0.3.2、DIAGNOSTIC_ONLY。
[事前登録](REGISTRATION.md)・[導出](DERIVATION.md)・[公開 API](PUBLIC_API.md)。
模型は step（σ=1/4）と flat（σ=0）。実際の物質や寸法への主張は扱わない。

## 実行環境と小試験

Python 3.10 以上、python-flint 0.9.0、FLINT 3.6.0 を用意する。
リポジトリの根で、package/ が親 10bfc1e の内容と一致することを確認する。
以下は POSIX シェルの例。出力先には新しいディレクトリを指定する。

```sh
export PYTHONPATH="$PWD/package"
cd examples/stepped-well-4-3
python3 -B registration.py
python3 -B -m unittest -v test_primary
python3 -B run.py pilot --out /tmp/stepped-well-4-3-pilot
```

小試験は [24区画](pilot_cells.csv) を各模型・各背面で実行する。
[全見出し](headers/lines.csv) をバイト単位で照合する。試験は登録した角における
右壁までの直接伝播との照合、w=1 の平井戸の式、零近傍の商の包み、
周期と上端の扱い、単調性違反での停止、1区画に至る分割経路を含む。

## 本番

Judge の承認後、Dig が研究 PC で以下を一度だけ実行する。
一度の起動で両模型を arb で計算し、全葉の観測式を再生する。
引数にはその研究 PC 上の新しい保存先を指定する。

```sh
python3 -B run.py full --judge-approved --out /path/to/new-stepped-well-output
```

## 出力

- `<模型>/<背面>/cells.csv` を j、次に i の昇順で出す。COUNTED は N に
  0以上の整数を記録する。0 は NO_SOLUTION、正の整数は ANSWER。
  UNDECIDED の N は空で、両角が違えば BOUNDARY、符号等を確定できなければ SIGN。
- 集計列 N0 から N6 は該当する区画数。計数後の範囲検査には、両端で
  Neumann 分離して作用素の形式域を広げ、井戸内部の段を取り除く上界を使う。
  外部に負の固有値はなく、内部で負となり得るのは nπ < Rw ≤ 16 の
  n=0,1,…,5 の高々6個。算出値をこの範囲へ切り詰めない。
- `corners.jsonl` に各区画の左下と右上の根拠を記す。branch は axis（R=0 または
  w=0）、plus、minus、zero、uncertain。A,X,F は採用した式の符号で、
  + と - は厳密、0 は厳密な零、? は符号不明。解析的な軸の処理では空欄を使う。
  left_nodes と right_nodes は半区間での節数、count は上端を除いた個数。
- 本番の `ledger.jsonl` と `CLAIMS.md` は各模型の arb/ に一組。
  小試験は各組の `cell-ii-jj/` に区画ごとに一組ずつ。葉は元の区画そのもの。
  観測は π と両角の12量ずつ。正負と零の3組の式から採用する枝を必ず確認する。
  `INTERVAL_MATCH` は観測の再生結果であり、分類規則の検査は別に行う。
- 出力直下の `metrics.csv` に秒単位で記録する。cover_seconds は台帳の作成と
  構造検査を含む cover.run、replay_seconds は全葉を指定した check.verify。
  小試験はそれぞれ24回分を合計。事前の見出し照合や背面同士の比較は計時外。
- 出力直下の `SOFTWARE_FINDINGS.md` に検査結果を残す。単調性は探索中と
  CSV の読み直し時に検査し、違反は例外で止める。背面同士では決定と角の記録を
  照合し、対応する観測区間が交わるか調べる。途中停止した出力は採用しない。

## 保存した小試験

[部品の所見と結果](SOFTWARE_FINDINGS.md)・[集計](pilot/metrics.csv)・
[段ありの角](pilot/step/arb/corners.jsonl)・[段なしの角](pilot/flat/arb/corners.jsonl)。

```sh
(cd headers && sha256sum -c SHA256SUMS)
(cd pilot && sha256sum -c SHA256SUMS)
```
