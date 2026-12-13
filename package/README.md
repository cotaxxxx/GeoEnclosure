# GeoEnclosure 0.1.0

- 出力は **DIAGNOSTIC_ONLY**。区間で包み、何が読めたかを記録する。自己試験や照合に通っても、数学的証明を主張しない。
- 何を測るか（Measure）は使う AI が決める。頭書きの `claim`、`excluded`、`conventions`、`limits` はすべて必須。除外や内側の上限がなければ、それぞれに「なし」と書く。
- 要約を引用するときは **主張 claimed・除外 excluded・未決 undecided** を必ずそろえる。分母は先に外した範囲も含む全体。葉数と体積の両方を示し、未決の理由も残す。

Python 3.10 以上。Arb は任意の追加部品 python-flint 0.9.0 で使える。入っていなければ標準ライブラリだけで動く。区間の意味、外向きの丸めと判定の前提は [API.md](API.md)、記録を読むための正本は [LEDGER_FORMAT.md](LEDGER_FORMAT.md)。

## まず自己試験

`package/` または配布 zip を展開したディレクトリで実行する。

```sh
python -m geoenclosure.selftest
python -m geoenclosure.selftest --backend stdlib
```

ネットも pip も使えない環境では、zip のまま Python の探索パスに入れられる。次の例では zip のあるディレクトリで起動する。

```python
import sys
sys.path.insert(0, "geoenclosure-0.1.0.zip")
from geoenclosure import box, check, cover, enclose, krawczyk, ledger, read
```

端末なら `PYTHONPATH=geoenclosure-0.1.0.zip python -S -m geoenclosure.selftest --backend stdlib` で試せる。自己試験は一時ディレクトリを使い、最後に `FAILURES 0` と表示して終了コード 0 を返せば合格。

Arb を使うときはソースのルートで次を実行する。

```sh
python -m pip install '.[arb]'
python -m geoenclosure.selftest --backend arb
```

`python -m pip install .` には追加依存がない。`python -B build_backend.py` で配布用 zip と wheel を `dist/` に作り、SHA-256 を表示できる。ビルドも標準ライブラリのみで行う。PyPI 登録は行っていない。

`backend="auto"` は Arb を優先する。固定版と違う場合や FLINT の版が読めない場合は開始前に止まる。`backend="stdlib"` なら flint を読み込まない。土台は計算中に切り替えない。Arb の設定を変える並列実行は対象外。

## 頭書きを計算前に commit する

台帳のハッシュだけから、計算の前に宣言があったかは分からない。合格の題では、**各題・範囲・土台ごとに頭書き一行を先に Git に commit し、時刻とハッシュを残す**。ほかの利用でもこの手順を勧める。Git の操作は計算を行う側が管理する。部品はオフラインでも動き、リポジトリを自動変更しない。

例として、正の区間で一次元の方程式を調べる。次を `problem.py` に置く。

```python
from geoenclosure import box, cover, enclose as en, krawczyk as k, ledger

header = ledger.Header(
    problem=ledger.Problem("正の根", ["x"], "F(x) = x² - 2",
                           [["sub", ["sq", ["axis", 0]], ["q", "2"]]]),
    domain=box.Box([(1, 2)], backend="stdlib"),
    claim="区間内の F の零の個数を数える。",
    excluded="なし",
    conventions=ledger.Conventions("両端を含む。", "なし"),
    budget=1,
    limits="なし",
)

def classify(tile):
    result = k.test(tile, lambda z: (en.sq(z[0]) - en.point(2),),
                    lambda z: ((en.point(2) * z[0],),))
    if result.status == k.KStatus.UNIQUE_ROOT:
        return cover.DECIDED("roots=1")
    if result.status == k.KStatus.NO_ROOT:
        return cover.NO_SOLUTION
    return cover.UNDECIDED("KRAWCZYK")
```

最初に行うのは頭書きの登録まで。以下では利用者の作業リポジトリのルートに新しいファイルを置く。既存の登録を使い回さず、変更時は新しい登録を作る。

```sh
python -c 'from problem import header, ledger; open("header.jsonl", "xb").write(ledger.header_bytes(header))'
git add -- header.jsonl problem.py
git commit -m "Register the problem and header before calculation" -- header.jsonl problem.py
git log -1 --format='%H %cI' -- header.jsonl
git show HEAD:header.jsonl | python -c 'import sys, hashlib; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'
```

計算に進む時は、登録 commit の 40 桁を環境変数 `GE_REGISTRATION` に指定する。下の例は Git から取り出した行と計算に使う行を末尾 LF まで比較する。別の環境で計算する場合も、commit から取り出した行を一緒に渡し、同じ比較を先に行う。

```python
import os
import subprocess
from problem import header, classify, ledger, cover
from geoenclosure import check

ref = os.environ["GE_REGISTRATION"]
registered = subprocess.check_output(["git", "show", ref + ":header.jsonl"])
if registered != ledger.header_bytes(header):
    raise ValueError("登録した頭書きと計算条件が違います")
summary = cover.run(header, classify, out="result")
report = check.verify("result", leaves=[0], backend=header.backend)
print(summary.claimed, summary.excluded, summary.undecided)
print(report.replay)
```

`run` は全必須欄を検査し、頭書きを出力してから最初の判定を呼ぶ。新しい出力先だけを使い、途中の例外では書きかけのファイルを残す。正常終了時は、書き出した記録を読み直し、敷き詰めと要約を確認して `ledger.jsonl` と `CLAIMS.md` を完成させる。

## 数と体積を読むとき

**外側の判定回数は、同じ問題の定義の中でしか比べられない。** 一回の `classify` の内側に位置の探索などを寄せると、外側の判定回数は小さく見える。内側の回数・深さ・適用単位は `limits` に書き、問題側で上限を守る。外側の `budget` は内部節点での二分も 1 回と数える。予算が尽きれば、未訪問の箱がすべて未決の `BUDGET` として残る。

- `NO_SOLUTION` は「解なし」という答えを得た主張。宣言済みの対象外に箱全体が入るときだけ `EXCLUDED` を使う。
- 共有面は両側から包む。根の所属は問題の規約と判定で管理する。パラメータごとの個数を別のパラメータ範囲の個数と足さない。
- `check.verify("result")` はファイル二つだけから有理数で構造と集計を照合する。Arb のない環境でもここまで確認できる。構造だけの確認では有理数は Fraction で返る。
- `leaves=[...]` を指定すると、同じ土台、精度、Arb なら同じ二つの版で、指定した観測式だけを包み直す。`INTERVAL_MATCH` と `STATE_MATCH` を分け、未訪問は `NOT_EVALUATED` と報告する。元の分類の妥当性や除外条件の真偽は別の監査で確かめる。

## 段 2 の範囲

[一次式の頭書き](https://github.com/cotaxxxx/GeoEnclosure/commit/5acbd9a717698e8b54673fc27cdfecebb9f02eb2) と [演算の頭書き](https://github.com/cotaxxxx/GeoEnclosure/commit/9683c8285399b3e7e18df40fc55af920dc431d6d) を両土台で事前登録した。自己試験はこの小例と人工の異常例を使う。合格の題の本番は含まない。[2-1 の暫定時間](ESTIMATE_STAGE2.md) は段 4 の小範囲の試験で見直す。
