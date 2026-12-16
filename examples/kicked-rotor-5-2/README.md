# 実験数学 5-2　蹴られた回転子の正の束

Astra 担当。基点は GeoEnclosure 0.3.2 の `10bfc1eb4b60d84594215f904a4f7efd394906e5`。
トーラス上の古典写像で固定点と最小周期2の軌道を数える。証拠の格は **DIAGNOSTIC_ONLY**。

**現在の段階は小さい試しまで。** [事前登録](METHOD.md)と[試しの結果](TRIAL_REPORT.md)を参照。
本番の実行は Judge が承認した後、研究 PC の Dig が模型ごとに一度だけ行う。

| ファイル | 役割 |
|---|---|
| [METHOD.md](METHOD.md) | 1変数への消去、対角線、整数の枝、安定性、検算、二分の上限 |
| [prereg/](prereg/) と [PREREG_SHA256.txt](PREREG_SHA256.txt) | 計算前に固定した見出し4本と共通の24区画 |
| [declarations.py](declarations.py) | パラメータ、上限、登録した11個の観測式 |
| [kernel.py](kernel.py) と [rules.py](rules.py) | 区間で包む計算と整数での判定 |
| [run.py](run.py) と [records.py](records.py) | 外側の被覆、保存、検算、照合 |
| [verify.py](verify.py) | 台帳の全葉、角度帯の終端、区画の組の再生 |
| [evidence/](evidence/) | 試しの出力4組。模型名は main が c=3/2、check が c=0 |
| [PUBLIC_API.md](PUBLIC_API.md) と [SOFTWARE_FINDINGS.md](SOFTWARE_FINDINGS.md) | 使用した公開機能と所見 |

## 読み直し

このフォルダで実行する。Python 3.10 以上。隣接する基点の package/ を明示的に
読み込む。作業ツリーにキャッシュを書かないように以下は -B を指定。
Arb には python-flint 0.9.0、FLINT 3.6.0 が必要。パッケージ内部の関数を呼ばない。
Git の改行変換を無効にし、登録した LF を保持する。出力や再生の前に
PREREG_SHA256.txt と見出しのバイト列をプログラムが確認する。

```sh
python -I -B test_smoke.py -v
python -I -B verify.py evidence/main_stdlib
python -I -B verify.py evidence/check_stdlib
python -I -B verify.py evidence/main_arb
python -I -B verify.py evidence/check_arb
```

test_smoke.py は保存した試しだけを対象とする。見出しの再生とは別に、角度の継ぎ目、
厳密な符号、検算時の停止、backend 間の一致、設計書 §5 の閉じた式、
複製した角度台帳の上下端の改変を確認する。閉じた式による採点は分類器に入らない。

## 試しの新規実行

出力先は新しいフォルダを指定する。既存のフォルダには書き込まない。
次は例であり、保存済みの証拠は上の読み直しだけで確認できる。

```sh
python -I -B run.py --mode smoke --model main --backend stdlib --out /path/to/new-smoke-main
```

模型名は main または check、backend は stdlib または arb。
試しの外側の領域も平面全体に固定した。選ばなかった部分木は INCOMPLETE の一葉にまとめる。
ここでも package が見出しの固定観測を記録する。角度の探索と CSV は選択した24区画だけ。
このため CLAIMS.md の未決の葉数や体積比は、試しの24区画内の未決率と異なる。

## 研究 PC への引き渡し

本番はまだ行っていない。実行承認の後に限り、Dig が環境変数 JUDGE_EXECUTION に
**今回の本番実行を承認した記録の40桁の commit** を、RUN_DIR に新しい親フォルダの
絶対パスを設定する。引数の書式だけを検査するので承認の内容は実行者が確認する。
本番の backend は arb のみ。各模型の run.py の終了までに読み直しも完了する。
不一致、例外、途中停止時はそこで止め、出力を保存して報告する。自動再試行は行わない。

```sh
set -eu
: "${JUDGE_EXECUTION:?}" "${RUN_DIR:?}"
python -I -B run.py --mode full --operator Dig --judge-execution "$JUDGE_EXECUTION" --model main --backend arb --out "$RUN_DIR/main"
python -I -B run.py --mode full --operator Dig --judge-execution "$JUDGE_EXECUTION" --model check --backend arb --out "$RUN_DIR/check"
```

## 出力の読み方

- cells.csv は i,j,status,f_e,f_h,f_i,n_e,n_h,n_i,reason の順。未決の数欄は6つとも空。
  e は楕円型、h は双曲型、i は反転双曲型。f は固定点、n は向きを忘れた周期2軌道。
- ledger.jsonl と CLAIMS.md は GeoEnclosure 0.3。roots=k の k は6成分の和。
  型ごとの個数は CSV と角度台帳に記録する。判定不能と除外を混同しない。
- angles.jsonl の先頭は版、模型、選択、承認、ソースと見出しの SHA-256。
  続く各行は1区画。attempts は親からの先行順で、path は K,L,K,L に沿った
  左0・右1。observed は固定観測の順。circles の f は固定点、B は (k,m)=(0,0)、
  ほかは k:m。各 bands 要素は [深さ,番号,F下,F上] を基本とし、根の候補なら
  d または P の上下端、B のときはさらに f の上下端を持つ。
  深さ d、番号 s は角度を1周の [s/2^d,(s+1)/2^d] に制限する。
  上下端はすべて整数で、2^48 で割って読む。c=0 の P は根での条件つき評価を含む。
  不成立の試行には失敗までの記録が残る。
- timing.json、verification.json、SHA256SUMS.txt は実行時間、再生結果とファイルのハッシュ。
  完了には PASS と全ファイルが必要。外部の記録に残したハッシュと照合して使う。

verify.py は探索を再実行せず、登録式を全葉で再生して、保存した終端帯の上下端を再計算する。
候補のまとまりは符号の確定した帯どうしの隙間を巡って数え直し、低い子からの順序、
上限、枝の交換、2つの指数の式、CSV の各行と台帳の判定を照合する。
内部節の二分が必須だったか、未決の箱がもっと細かく分ければ決まるかは検証しない。
端点評価と符号の読み方は正の束のコードを共有している。他の束との独立照合は監査の担当。
