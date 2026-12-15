# 実験数学 4-2　正の束　両背面で二量子ビットを分類する

GeoEnclosure 0.3.2、DIAGNOSTIC_ONLY。
[事前登録](REGISTRATION.md) に数式・判定・打ち切りを、
[公開 API 一覧](PUBLIC_API.md) に部品との接点を記す。
本題は `plus0`、答え合わせは `zero1`。どちらも p, q の閉区画全体に対する分類。
実在の装置への主張、境界の閉形式の導出、点の個数の合計は扱わない。

## 準備

リポジトリの根から実行する。Python 3.10 以上と python-flint 0.9.0
（FLINT 3.6.0）が必要。実行環境を隔離し、対応する wheel から事前に導入する。
`package/` は起点 `10bfc1eb4b60d84594215f904a4f7efd394906e5` のまま使う。
以降は POSIX シェルでの例。出力先には存在しないディレクトリを指定する。

```sh
export PYTHONPATH="$PWD/package"
cd examples/entanglement-4-2
python3 -B registration.py
python3 -B -m unittest -v test_primary
python3 -B run.py pilot --out /tmp/entanglement-4-2-pilot
```

実行時に [登録した全見出し](headers/lines.csv) の再生成結果と保存したバイト列を照合する。
テストでは登録区画の四隅と中心で密度行列、部分転置、Pauli 行列のトレースから
8個の値を有理数で別計算する。人工的な符号を使う試験で打ち切りと矛盾停止も確かめる。
小試験は [指定24区画](pilot_cells.csv) を各模型・各背面で実行する。

## 本番は Judge の承認後、Dig が研究 PC で一回だけ実行する

次の一回の起動で両模型・両背面を扱う。事前登録および実装のコミットを確認し、
本番出力は小試験とは別の新しい場所に保存する。

```sh
python3 -B run.py full --judge-approved --out /path/to/new-4-2-output
```

## 出力と読み方

- `<模型>/<背面>/cells.csv` は j 昇順、同じ j では i 昇順。
  `COUNTED` は class に SEP、ENT、BELL のいずれかと reason に ANSWER を記す。
  `UNDECIDED` は class が空欄で理由を残す。両背面は (i,j) で対応させる。
- 本番は `<模型>/<背面>/` に一組の `ledger.jsonl` と `CLAIMS.md` ができる。
  小試験は離れた24区画それぞれの `cell-ii-jj/` に一組ずつできる。
  台帳の葉は常に元の区画単位。台帳の順序は下側優先のため CSV の行順に依存しない。
- `traces.jsonl` は各区画の内側の箱の検査回数、到達深さ、訪問順の
  `[path, signs]` を保存する。空の経路が根、0 は下側、1 は上側。符号列は
  D, x, y, z, xy, xz, yz, xyz の順で、+ と - は厳密、0 はちょうど零、? は零を含む。
  内側の証拠は台帳の8観測と区別して読む。全葉の再生で分類器自体は再実行されない。
- `metrics.csv` の cover_seconds は `cover.run` 全体（書き込み・構造検査込み）、
  replay_seconds は別途実行した全葉の `check.verify`。単位は秒、小試験は24件の合計。
  見出し照合、CSV 出力、区画間の比較は計時外。
- 出力直下の `SOFTWARE_FINDINGS.md` に、両背面の差を区画ごとに記す。
  8式の観測、区画ごとの判定、理由、探索経路をそれぞれ比較する。
  途中停止を成功扱いしない。矛盾時は該当箱の情報を記し、例外を伝える。
  完了には終了値0、4組の集計および比較結果を要する。

## 小試験の記録

[結果と所見](SOFTWARE_FINDINGS.md)、[4組の計時と集計](pilot/metrics.csv)、
[全見出しのハッシュ](headers/lines.csv) を参照。小試験の保存物は次の2行で照合できる。

```sh
(cd headers && sha256sum -c SHA256SUMS)
(cd pilot && sha256sum -c SHA256SUMS)
```
