# 研究 PC 用手順：独立検算束の一回実行と原本登録

2026-12-08 JST · **INDEPENDENT_CHECK / DIAGNOSTIC_ONLY · 本書は実行許可を兼ねない**

対象は `chatgpt/lagrange-points-20261208` の `examples/lagrange-points/` に登録した、chat の差分監査を通った一つの固定束である。範囲の承認 `64f3d33c4c57e376240a8acbe1e1c4e8004b4200` は準備・実装の承認であり、以下の実計算には別の Judge 実行承認が要る。

## 1. 開始条件

Dig は、束の完全な commit、今回の chat 差分監査 commit、Judge の実行承認 commit を確認し、実行 identity に記録する。三つを別の記録として扱う。正の束のソースや結果を本束へコピーしない。

研究 PC が専用で使用でき、**三軸の E1–E4 が停止しており、今回と重ならない**ことを運用担当が確認する。Judge が順序を決める。確認できない場合は開始しない。

実行先は新規ディレクトリとする。既存の計算結果、正の束、三軸の作業先を上書きしない。初回の途中結果を消して同じ計画をやり直さない。再実行、予算変更、並行実行、対象選別は別の判断として Judge に報告する。

## 2. 取得・同一性・ビルド

固定した commit のこのディレクトリを、清潔な作業先へ置く。束の SHA-256、全登録ファイルの照合、Python・OS・CPU・開始時刻を記録する。依存は Python 3.10 以上と標準ライブラリである。必要な実行環境がなければ、その事実を記録して停止する。

このディレクトリを作業場所として実行する。

```bash
sha256sum -c SHA256SUMS.txt
python3 --version
bash build.sh
```

ハッシュ不一致、構文検査・人工入力確認の不成功、必要ファイルの欠損があれば止める。ビルド結果・ログを保存する。ビルドは実際のラグランジュ点を測る入口ではなく、構文と人工入力だけを確認する。

## 3. 所要時間の目安と固定予算

実計算はまだ行っていないため、完走までの実測見積りはない。運用上は次の上限を確保する。

| 工程 | 予算 |
|---|---|
| naive | CPU 7,200 秒、壁時計 7,200 秒。根証明の準備を含む |
| geo | naive 終了後に同じ CPU・壁時計予算。根証明を別に計算し費用を含む |
| 各版の独立検査 | それぞれ壁時計 7,200 秒、別工程 |
| 停止時の保存・終了 | 各実行で最大 60 秒。追加の数学的作業をしない |

二版の本計算は最大で約 4 時間、両版の独立検査も合計最大約 4 時間である。これは予算上限の合計であり、8 時間で数学的完了を見込むという意味ではない。準備・原本登録・停止時の保存時間を別に見込む。

評価箱上限は版ごとに 2,000,000、最大深さは 72。CPU・壁時計・評価箱数のうち最初に検出した上限で新しい計算を止める。チェックは箱の処理前と根証明の各操作前に行う。時間、幅、未決件数を見て上限を伸ばさない。二版間で未使用予算を移さない。

## 4. 二版の実行

以下の commit 値には、運用担当が確認した完全な 40 桁 SHA を入れる。出力先はまだ存在しないパスを指定する。

```bash
python3 -B run_comparison.py \
  --output /absolute/new/lagrange-independent-run \
  --bundle-commit <bundle-full-commit> \
  --chat-audit <chat-audit-full-commit> \
  --judge-approval <judge-execution-full-commit> \
  --nonconcurrency-declaration 'operator verified equator E1–E4 stopped and PC dedicated'
```

`run_comparison.py` は naive、geo の順に直列で実行し、`naive/`、`geo/` と `COMPARISON.json` を保存する。幾何・予算の上書き引数は設けない。naive が BUDGET または UNRESOLVED でも、そのことを記録し、geo に同じ独立の予算を与える。

naive が INCONSISTENT または PARTIAL、実行障害・非零終了コード、operator の TERM/INT に至った場合は、その後の新規計算を止める。未着手の geo は `COMPARISON.json` に `status: PARTIAL`、`execution: NOT_STARTED` と理由を残す。異常を成功扱いにして次へ進まない。

個別入口は次である。通常の二版比較では上の比較入口を使い、個別入口を再試行用に使わない。

```bash
python3 -B run_case.py \
  --variant naive \
  --output /absolute/new/one-variant-run \
  --bundle-commit <bundle-full-commit> \
  --chat-audit <chat-audit-full-commit> \
  --judge-approval <judge-execution-full-commit> \
  --nonconcurrency-declaration 'operator verified equator E1–E4 stopped and PC dedicated'
```

標準出力・標準エラー、開始・終了時刻、終了コード、環境情報も保存する。外部から停止する必要があるときは TERM を送り、保存・終了を確認する。停止後 60 秒を超えて終了しなければ強制終了とその時刻を記録する。保存猶予に新しい箱判定や根証明を続けない。

## 5. 結果原本の保全

各版の原本は次のファイル群である。

| ファイル | 内容 |
|---|---|
| `RUN.json` | 固定束、承認記録、入力・環境・実行 identity |
| `ROOT_CERTIFICATES.jsonl` | スラブ×L1…L5 の根証明、失敗・未完の理由を含む |
| `SIGN_LEDGER.jsonl` | 全ノード、分割、証明葉、未決葉、未処理前線 |
| `RESULT.json` | 状態、件数、厳密な有理体積、深さ、CPU・壁時計。根証明準備時間を別記 |
| `RESULT_SHA256SUMS.txt` | 上記の結果原本のハッシュ |

台帳行の `cpu_seconds`、`wall_seconds` はその箱の操作費用（根証明不成功の行では根の準備時間）であり、累積時計と混同しない。根証明書の行時間は直前の出力からの時間である。これらの行を単純に足して総時間にせず、総時間は `RESULT.json` で報告する。共通根証明を両版で計算した費用も総時間へ含める。

成功した箱だけを取り出さず、失敗した根証明、途中行、未処理の箱、ログを含む原本全体を残す。終了後に実行ディレクトリで照合する。

```bash
sha256sum -c RESULT_SHA256SUMS.txt
```

結果原本を編集して状態を変えない。最終記録の欠損は PARTIAL として保全する。INCONSISTENT は、相反する生区間・式・入力・箱 ID を添えて直ちに報告する。メモリ不足、プロセス障害、ハッシュ不一致も記録し、採否を自己判断しない。

## 6. 別実装による独立検査

各版の結果原本を保持したまま、次を一回ずつ実行する。

```bash
python3 -I -B verify_certificate.py /absolute/new/lagrange-independent-run/naive
python3 -I -B verify_certificate.py /absolute/new/lagrange-independent-run/geo
```

検査器はそれぞれ壁時計 7,200 秒を上限とし、producer のソースを import しない。根の区間と一意性、符号の正下端、全木、最終葉の有理被覆、状態を再計算する。出力は各版の `INDEPENDENT_CHECK.json` と `INDEPENDENT_CHECK_SHA256SUMS.txt`。producer の `RESULT_SHA256SUMS.txt` は変更せず、独立検査の原本を別のマニフェストで固定する。

| 終了コード | 意味 |
|---:|---|
| 0 | 数学的 COVERED と証明書検査の完了を確認 |
| 1 | BUDGET / UNRESOLVED / PARTIAL の未完状態として記録が整合 |
| 2 | 証明書・台帳の不正、検査自体の未完または検査予算切れ |

コード 1 を数学的成功と報告しない。コード 2 では原因と検査済み範囲を保存する。独立検査の再実行や予算延長は本手順から自動で行わない。

## 7. 古典比較・登録・監査への引渡し

[CLASSICAL_CHECKS.md](CLASSICAL_CHECKS.md) の閉じた式・固定した JPL 文書の地球–月例・指数の検算を、保存済み証明書に対して行う。追加の実 μ の根探索や試料選び直しはしない。文献値との不一致や証明書不足もそのまま記録する。

Dig は二版の全結果原本、独立検査、ビルドと環境、実行ログ、古典比較の記録、全ハッシュを登録し、固定した束 commit と結果 commit を chat に渡す。chat が本束の結果を監査し、正の束との五点の区間・一意性・被覆の状態を照合する。二本の結果が食い違えば、両方を保全して Judge に報告する。

この後に Judge が独立検算の採否を決める。main への反映、正の束の置換、公開の判断を、本手順の一回実行から自動で行わない。
