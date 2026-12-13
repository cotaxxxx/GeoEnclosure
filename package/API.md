# GeoEnclosure v0.1　公開 API

2026-12-13　Astra　`GE_PACKAGE_V0_1_DESIGN_APPROVAL`　段 1（実装前）

**Python 3.10 以上と `python-flint==0.9.0` が必要。** python-flint を導入できない環境では使えない。追加の外部依存は置かない。配布名・import 名は `geoenclosure`、パッケージ版は `0.1.0`。実装段階の `pyproject.toml` でも同じ依存版を完全一致で固定する。[python-flint の配布情報](https://pypi.org/project/python-flint/0.9.0/) で合格試験の対象である Python 3.11 と 3.13 を含む対応範囲を確認した。両環境での動作確認は後段に残す。

- 出力の証拠等級は `DIAGNOSTIC_ONLY`。自己試験や台帳の照合に合格しても数学的証明を主張しない。
- 使う側が問題の定義と `classify(box)` を書く。何を測るか、座標、変形、主張する範囲、除外と境界規約は使う側が決める。
- `claim`、`excluded`、`conventions` のどれかが欠ければ判定を一度も呼ばない。要約は「主張・除外・未決」の三欄をそろえて引用する。

[承認設計書](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/448d435b3ba34dfba82f3b0ffcbe29a75abd1dd3/docs/ge_tool_20261213/DESIGN_GE_TOOL_v0_1_20261213.md)（SHA-256 `dadebcc0c8f55cc2d1fcd85ae16aeb812a8d0870d4a0096f670148a347cd2caa`）に基づく。ファイルの解釈と照合規則は [LEDGER_FORMAT.md](LEDGER_FORMAT.md) を正とする。以下は型と呼出し契約であり、実装やテスト結果を含まない。

## 呼び出す順序

1. `box.Box` で全範囲を定める。`ledger.Problem` に軸名、式、包み直す量を登録し、`ledger.Header` に主張・事前除外・境界規約・予算を渡す。
2. `cover.run(header, classify, out=...)` が検査済みの頭書きを書き、各箱を `classify` に渡す。使う側は必要に応じて `enclose`、`read`、`krawczyk` を呼び、一つの判定を返す。二分そのもの、予算管理、葉の書出し、集計は部品が行う。
3. `check.verify(out, leaves=...)` で完成した台帳を確認する。問題を定義したモジュールや `classify` の再読込みは不要。

以下で `Q` は `flint.fmpq`。`QInput` は Q、Python の整数、または台帳形式 §2 の有理数文字列。`bool`、`float`、小数や指数の文字列は受け付けない。`PathLike` は文字列か `os.PathLike[str]`。軸と葉の番号は 0 始まり。結果型の属性は読取専用、入力の列は取り込む際に固定する。不正な型には `TypeError`、不正な値・形・未宣言の理由には `ValueError`、I/O 異常には `OSError` 系を使う。異常を暗黙に除外や未決へ変換しない。

## 1　`geoenclosure.box`　有理数箱

| 公開する型・関数 | 契約 |
|---|---|
| `Box(bounds: Sequence[tuple[QInput, QInput]])` | 1 軸以上の直積。各軸の下端 < 上端。内部の `bounds` は Q の対のタプル、`dim` は軸数 |
| `Box.volume() -> Q` | 辺長の積を正確に返す |
| `Box.midpoint() -> tuple[Q, ...]` | 各軸の中点を正確に返す |
| `Box.split(axis: int) -> tuple[Box, Box]` | 指定軸の有理数中点で二分し、下側、上側の順に返す。共有面は両方の包みに含める |
| `Tile(path, box: Box)` | 検査用の一葉。`path` は根からの `(axis, side)` の対の列 |
| `check_tiling(domain: Box, tiles: Iterable[Tile]) -> Tiling` | 経路から箱を復元し、完全な二分木、下側優先の行順、全端点と総体積を照合する。不一致は `ValueError` |
| `Tiling` | `leaves: int`、`splits: int`、`volume: Q`。合格時だけ返す |

体積が一致しても重複・欠落があれば拒否する。共有面にある零の二重計上は、問題の境界規約と判定で防ぐ。固定パラメータは問題の定数とし、体積零の軸を足さない。

## 2　`geoenclosure.enclose`　端点から包む

`Interval` は有限な閉区間。`lo`、`hi` は外側に丸めた半径零の `flint.arb` で、点区間も許す。箱の有理数端点とは分けて持つ。演算は既定 128 ビット。精度の単位は二進ビットである。

| 公開する型・関数 | 契約 |
|---|---|
| `precision(bits: int = 128)` | 2 以上の作業精度を設定するコンテキスト。正常終了・例外ともに以前の精度を復元する |
| `interval(lo: QInput, hi: QInput) -> Interval` | 有理数の順序を確認してから、下端を下向き、上端を上向きに変換 |
| `point(q: QInput) -> Interval` | 有理数一点を包む。二進で厳密に表せないときは幅を許す |
| `from_arb(value: arb) -> Interval` | 有限の球の外側の両端を取り出す |
| `from_box(box: Box) -> tuple[Interval, ...]` | 箱を頭書きの軸順で変換 |
| `Interval.bounds() -> tuple[Q, Q]` | 現に保持する外側の二進端点を正確な有理数で返す |
| `Interval` の `+`、`-`、`*`、`/`、単項 `-`、`abs` | 区間どうしの演算。定数は `point` で渡す。除数が 0 を含めば `ZeroDivisionError` |
| `sq(x: Interval) -> Interval` | 両端と 0 を考慮する二乗。例えば [−2,3] は [0,9] |
| `sqrtp(x: Interval) -> Interval` | 下端が 0 以上なら単調性で平方根を包む。負を含むときは `ValueError`。非負性を別に示せた場合に限り、呼ぶ側が先に明示的に切る |
| `clip(x: Interval, y: Interval) -> Interval または None` | 共通部分。真に空なら `None`、接点だけなら点区間 |
| `hull(x: Interval, y: Interval) -> Interval` | 両方を含む最小の閉区間 |

演算順は台帳形式 §7 に従う。非有限の数値結果は `ArithmeticError`。広い球どうしを直接掛けて二乗したり、共通部分を一つの球に戻して得た端を再び広げたりしない。`cover.run` と葉の再評価は頭書きの精度を自分で設定し、呼ぶ側は途中で変更しない。精度を変える並列実行はこの版の契約に含めない。

## 3　`geoenclosure.read`　符号

`sign(x: Interval) -> Sign`。`Sign` の値は次の四つだけ。近似ゼロの閾値は設けない。

| 条件 | 値 |
|---|---|
| `lo > 0` | `Sign.POS` |
| `hi < 0` | `Sign.NEG` |
| `lo = hi = 0` | `Sign.EXACT_ZERO` |
| 上記以外で `lo ≤ 0 ≤ hi` | `Sign.CONTAINS_ZERO` |

[0,1] と [−1,0] はともに `CONTAINS_ZERO`。空集合や非有限値には符号を割り当てない。

## 4　`geoenclosure.krawczyk`　n 変数の根

`test(box: Box, F, jacobian, *, center=None, C=None) -> KResult`。n は箱の次元。`Vector` は n 個の `Interval` のタプル、`Matrix` は n 行の `Vector`。`F(Vector) -> Vector` は関数値の包み、`jacobian(Vector) -> Matrix` は行 i・列 j が ∂Fᵢ/∂xⱼ の包み。両方を呼ぶ側が用意する。パラメータが区間で動く場合、両関数は同じパラメータ範囲を包む。各パラメータで箱全体の連続微分可能性と、与えた包みの正しさを前提とする。

- `center` は箱 X の内点 z を表す長さ n の QInput 列。省略時は有理数中点。`C` は固定した n×n の QInput 行列。省略時は J(X) の各成分の外側両端の有理数中点から行列を作り、可能なら Q 上で逆行列を取る。逆が作れないとき、または指定した C が特異なら `UNKNOWN`。型・次元違い、中心の域外、呼出し側の例外はエラー。
- 点 z は区間で包んで F に渡す。`E = I − C J(X)`、`K = z − C F(z) + E(X − z)`、`q = max_i Σ_j sup |E_ij|` の上界を外向きに評価する。端の比較は元の有理数箱 X に対して行う。
- 一成分でも K と X が厳密に離れていれば `KStatus.NO_ROOT`。全成分が内部に厳密包含し、かつ q の上界が 1 未満なら `KStatus.UNIQUE_ROOT`。それ以外は `KStatus.UNKNOWN`。境界で接しただけで除外や一意性を返さない。
- `KResult` は `status: KStatus`、`image`（K の Vector）、`q_upper`（q の上界を表す有理数）を持つ。逆行列の段で停止したときだけ後二者は `None`。`UNKNOWN` から解の不存在を結論しない。一つの箱の一意性だけで探索全体の個数を決めない。

## 5　`geoenclosure.cover`　箱の探索

`run(header: Header, classify: Callable[[Box], Decision], *, out: PathLike) -> Summary`。`Header` と `Summary` は `ledger` の型。`out` は新規の出力ディレクトリ。既存の出力を上書きしない。`Decision` は次の五つのいずれかに限る。

| `classify(box)` の戻り値 | 処理 |
|---|---|
| `DECIDED(label: str)` | 答えが確定。`ANSWER` を付けて主張の葉にする。根の正の個数 k は `roots=k` |
| `EXCLUDED(reason: str)` | `reason` は事前に登録した `X_` で始まる符号。条件に箱全体が当たるときだけ使う。未登録なら直ちに停止 |
| `SPLIT(axis: int)` | 指定軸を二分する。葉は書かず、下側の子から深さ優先で続ける |
| `UNDECIDED(reason_code: str)` | 台帳形式 §4 の未決符号を一つ指定する。探索専用の `BUDGET` は指定不可 |
| `NO_SOLUTION` | 引数なしの定数。解がないことが決まったので主張の欄へ入れる |

一回の呼出しは一つの箱に対する判定 1 回。内部節点も数える。各判定の前に残り予算を調べ、使い切った時点で未訪問の箱をすべて `UNDECIDED`、`BUDGET`、`calls=0`、`observed=null` の葉にする。最後の判定が二分なら両子を残す。上限到達は正常な終了条件で、残りの箱を落とさない。台帳形式 §5 に従い、この台帳の T と未決理由を集計する。

`classify` 内の区間演算や補助計算は、外側の判定回数に重ねて数えない。補助探索も `run` で行う場合は別の頭書き、予算、出力先を使う。その未決を親に伝える際は原因に応じて `INNER_LIMIT` などを使う。異なる変数空間の体積を合算しない。

## 6　`geoenclosure.ledger`　定義と記録

| 公開する型・関数 | 契約 |
|---|---|
| `Problem(name, axes, formula, probes)` | 名称・軸名の列・式を記した文・台帳形式 §7 の再評価用の式の列。式はデータで、Python の呼出し先を指定しない |
| `Exclusion(code, where, reason)` | 宣言する符号、境界を含む対象条件、理由 |
| `Conventions(boundaries, singularities)` | 境界の数え方と特異点の扱いを表す二つの文 |
| `Header(*, problem, domain, claim, excluded, conventions, budget, evidence_grade="DIAGNOSTIC_ONLY", precision_bits=128)` | `Problem`、`Box`、主張の文、明示的な `"なし"` または空でない `Exclusion` 列、`Conventions`、正の整数を必須とする。形式・両パッケージの版は部品側で実値を設定し、固定版と照合する |
| `validate(header: Header) -> None` | 台帳形式 §§2–3、式の構造、軸番号、除外の重複、版と精度の整合を検査。構築時と探索開始前に適用 |
| `Leaf` | `path`、`box`、`decision`、`label`、`reason_code`、`calls`、`observed`。型と値の対応は台帳形式 §§4、7 |
| `Totals` | `leaves: int`、`leaf_fraction: Q`、`volume: Q`、`volume_fraction: Q` |
| `Summary` | `claimed`、`excluded`、`undecided`、`total` は各 `Totals`。`breakdown` は `(decision, reason_code, label)` から `Totals` への対応。`calls: int`、`budget: int`、`ledger_sha256: str` も返す |
| `render_claims(header: Header, summary: Summary) -> str` | 三欄と内訳を台帳形式 §§6、8 どおりの Markdown 文字列にする。末尾 LF を含む |

通常の書出しは `cover.run` が `ledger` を通じて一括管理する。利用者が手書きの葉や要約を差し込む入口は置かない。判定を始める前に頭書きを固定し、葉を順に書き、全体を照合してから `ledger.jsonl` と `CLAIMS.md` を完成させる。失敗時には未完成の記録を残し、正常な `Summary` を返さない。

**包み直す量の指定。** 例えば一次式の零を調べるとき、`probes` に `[["sub",["axis",0],["q","3/8"]]]` と書けば、判定を呼んだ各葉で第 0 軸から 3/8 を引いた区間を記録する。問題の式とどの量を照合するかは使う側が決める。部品がこの記録を生成するので、五つの判定に追加引数は要らない。台帳の式の評価では台帳形式 §7 の状態文字列を使う。`classify` が起こした例外は呼ぶ側に伝える。

## 7　`geoenclosure.check`　記録からの独立照合

`verify(out: PathLike, *, leaves: Sequence[int] = ()) -> CheckReport`。`out` 内の二ファイルだけを読む。指定した葉番号は本体の先頭を 0 とし、重複や範囲外は入力エラー。省略時は全体の構造・集計のみを照合する。

1. 頭書き・行の型・理由の符号・宣言との対応を読む。葉の経路から二分木と箱を再構成し、敷き詰め、予算、判定回数を照合する。
2. 全葉から三欄と内訳を再集計し、有理数で総和を確認する。元バイトの SHA-256 を計算し、再生成した要約を保存された要約と照合する。探索時の集計値を入力に使わない。
3. 指定葉に限り、固定した版・精度で頭書きの式を再評価する。元の `classify`、外部ファイル、探索関数を呼ばない。区間の両端と状態の一致を別々に報告する。

`CheckReport` の属性は `summary: Summary`、`tiling: Tiling`、`replay`。`replay` は指定した葉番号から結果のタプルへの対応で、各式の結果は `INTERVAL_MATCH` または `STATE_MATCH`。未訪問の葉ではその葉の値を `"NOT_EVALUATED"` とする。指定なしなら空の対応。未訪問や指定なしを数値再評価の合格件数に入れない。台帳の不正や照合不一致は `CheckError`（`ValueError` の派生）とし、箇所と理由を返す。数値の再現に必要な環境がそろわないときも一致を返さない。

この確認で保証するのは記録の整合と指定した量の再現まで。分類の根拠や問題固有の数学は独立の検算と監査の対象に残る。

## 合格の題への適用範囲

| 題 | 使う側に残る定義と判定 | 結果の読み方 |
|---|---|---|
| 実例 1 | μ ∈ [1/10000,1/2] を有理数箱とし、方程式、特異点の扱い、全域で根を数える条件を定義する。区間全体で個数が読めなければ二分または未決 | 各 μ について個数が一定と読めた範囲、除外、未決を別に出す。目標の個数は照合時だけに使う |
| 実験数学 2-1 | ①と②はそれぞれ独立した荷重箱と台帳。各軸を 6 回ずつ二分して 64×64 の閉区画を作る。区画の全荷重について判定し、位置の探索が尽くせなければ未決 | 各台帳の体積は荷重の面積。位置箱の体積は足さない。全区画を訪れるには内部 4,095 回と末端 4,096 回の計 8,191 回が外側で必要。両者が数えた区画を後で照合する |

いずれも部品本体に題名による分岐を置かない。公開された個数・地図・候補一覧を判定への入力に使わない。段 1 では上の契約を定めるところまでとし、実装・自己試験・題の作成は台帳形式の監査と Judge の確認後に進める。
