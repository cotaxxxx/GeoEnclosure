# 制限3体問題のラグランジュ点｜GeoEnclosure の実例（事前登録）

2026-12-08 JST · DIAGNOSTIC_ONLY · 作る側：Claude Code · chat の監査待ち · **まだ実行していない**

すべての $\mu\in[10^{-4},1/2]$ で、有効ポテンシャル $\Omega$ の停留点が平面から二天体を除いた集合にちょうど 5 つあることを、同じ条件の二つの版で確かめる計画と再現コード。[計画](PLAN.md) · [導出](DERIVATION.md) · [固定入力](PLAN_INPUTS.json)

| | 素朴版 | GeoEnclosure 版 |
|---|---|---|
| Measure | $(\Omega_x,\Omega_y)$ を式のまま | 軸外は多項式 $Q_1,Q_2$、軸上は $\varphi=\Omega_x(x,0)$ |
| Enclose | 自然な区間拡張、二次元の Krawczyk 法 | 同じ区間演算。$L_4$ は $(Q_1,Q_2)$、$L_1$〜$L_3$ は一次元の Krawczyk 法 |
| Read | 上下の半平面を箱で覆う | 上半面だけ。下半面と $L_5$ は鏡像 |
| 共通 | 領域の分け方と補題（遠方・天体の近く）、箱と二分の規則、binary64 の外向き丸め、予算（帯ごとに $2^{20}$ 回）、合否の基準 | 同じ |

## ファイル

| ファイル | 役割 |
|---|---|
| `PLAN.md`、`DERIVATION.md`、`PLAN_INPUTS.json` | 検証方法（実行前に固定） |
| `src/lagrange_kernel.c`、`build.sh` | 区間演算の計算核とビルド。外部ライブラリなし |
| `run_case.py` | 実行器（両版、古典との照合、`RESULT.json`） |
| `verify_certificate.py` | 別系統の読み直し。実行器も計算核も読み込まず、整数と有理数だけ |
| `LITERATURE.json` | 古典との照合の入力（文献値は**未記入**。下記） |
| `smoke_checks.py`、`SMOKE_INPUTS_*.json`、`SMOKE_LITERATURE.json`、`SMOKE_CHECKS.txt` | 作業機での確認（主張の範囲の外の人工入力）とその記録 |
| `SHA256SUMS.txt` | 上のファイルの SHA-256（`build.sh` が最初に照合する） |

## 作業機の確認

```sh
bash build.sh
python3 -B smoke_checks.py
```

確認するもの：計算核の基本演算と各式の包み（有理数・固定小数点との照合）、領域の判定、敷き詰めの検査、主張の範囲の外の二つの $\mu$ の範囲（$[5/8,21/32]$ と $[1/20000,1/19000]$、予算 $2^{16}$）での一通りの実行と読み直し、再実行でのバイト一致、中断の記録、台帳を書き換えたときに読み直しが気づくこと。記録は [SMOKE_CHECKS.txt](SMOKE_CHECKS.txt)。これはコードの確認で、結果でも監査でもない。

## 研究 PC で実行する際の手順

前提：chat の監査が済み、Judge の実行承認の commit があること。三軸の E1〜E4 と同時に流さない。時間を記録するので、ほかの重い計算と重ねない。実行は 1 回だけで、入力・予算・分割を変えた再実行はしない。

1. 固定した commit を新しいディレクトリに取り出し、`examples/lagrange-points/` に入る。
2. `bash build.sh`。最初に `sha256sum -c SHA256SUMS.txt` を行う。必要なものは C コンパイラ（`cc`）と Python 3.10 以降の標準ライブラリだけ。`build/BUILD.json` の `lk_env` が 15 でなければ停止して報告する（浮動小数の前提が満たされていない）。
3. `python3 -B smoke_checks.py` を流し、`all ok` と、二つの「digest of ledgers and tubes」が [SMOKE_CHECKS.txt](SMOKE_CHECKS.txt) の値と一致することを確かめる。一致しなければ、研究 PC の浮動小数の挙動が作業機と違うので、停止して報告する。
4. 実行する。大文字は実際の値に置き換える。出力先は新しいディレクトリにする。

```sh
python3 -B run_case.py --inputs PLAN_INPUTS.json \
    --bundle-commit BUNDLE_GIT_SHA --judge-execution JUDGE_EXECUTION_GIT_SHA \
    NEW_OUTPUT_DIRECTORY
(cd NEW_OUTPUT_DIRECTORY && sha256sum -c RESULT_SHA256SUMS.txt)
python3 -I -B verify_certificate.py NEW_OUTPUT_DIRECTORY
```

5. 出力のディレクトリを丸ごと保全し、`RESULT.json`・`INDEPENDENT_CHECK.json`・`CLASSICAL.json`・`RUN.json`・`BUILD.json`・`run.log`・`RESULT_SHA256SUMS.txt` と台帳を登録する。採否は chat の監査のあと Judge が決める。

**時間の目安**（作業機の 1 コアで人工入力を測った値からの上限。実行はどれも 1 スレッド）：

| 段階 | 1 回あたり | 上限の見積もり |
|---|---|---|
| 箱の符号の判定 | 約 11〜14 µs | 1 版で最大 $13\times2^{20}$ 回 ≈ 3 分 |
| 管の判定（素朴版） | 約 125 µs | 予算がすべて管に使われた場合で 1 版 約 30 分 |
| 読み直し | 葉 1 枚 約 20 µs、管の区切り 1 本 約 0.2 ms | 通常は実行器と同程度。最悪で 1 時間程度 |

予算は回数で決まっているので、計算量には上限がある。全体で 1 時間以内を見込む。GeoEnclosure 版は数秒〜数分の見込み。メモリは通常 1 GB 未満、管の区切りが極端に多い場合でも数 GB。台帳は帯ごとの gzip で、最悪でも合計数百 MB。

**停止の条件：**

- `SHA256SUMS.txt` の不一致、ビルドの失敗、`lk_env` ≠ 15、手順 3 の不一致：実行せずに報告する。
- 実行器が 3 時間を超えた、またはメモリが 8 GB を超えた：Ctrl-C（SIGINT）を 1 回送る。実行器は処理済みの帯までを PARTIAL として `RESULT.json` に書いて終わる。そのまま保全して報告する。
- 素朴版が BUDGET になるのは想定内の結果で、停止の理由ではない。予算は延ばさない。
- 読み直しが `agreement: False` を返したら、出力を保全して報告する（再実行しない）。

## 未了の点

- **文献値.** `LITERATURE.json` に文献値が入っていない。作業機から出典（NASA/JPL の Three-Body Periodic Orbits API）のホストに届かなかったためで、記憶からは書いていない。実行の前に、出典から $\mu$ と $L_1,L_2,L_3$ の値を転記した項目を足し、`SHA256SUMS.txt` を作り直して登録する必要がある（項目の形は `SMOKE_LITERATURE.json` と同じ）。
- 主張の範囲 $\mu\in[10^{-4},1/2]$ の計算は、作業機では一度も流していない。予算内に収まるかどうかは実行してはじめてわかる。
