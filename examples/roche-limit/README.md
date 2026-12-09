# ロッシュ限界｜GeoEnclosure の実例 2（事前登録）

2026-12-09 JST · DIAGNOSTIC_ONLY · 作る側：Claude Code · chat の監査待ち · **本番はまだ実行していない**

古典的なロッシュの問題（質量比 0、剛体球の惑星、円軌道、同期回転、一様で縮まない流体の楕円体）で、平衡の列の上の $\mu=\Omega^2/(\pi G\rho)$ がただ一つの最大を持つことを、同じ条件の二つの版で確かめ、最大の値・位置・距離の係数 $(4/(3\mu_{\max}))^{1/3}$ を保証つきの区間で与える計画と再現コード。[計画](PLAN.md) · [導出](DERIVATION.md) · [固定入力](PLAN_INPUTS.json) · [文献](LITERATURE.json)

| | 素朴版 | GeoEnclosure 版 |
|---|---|---|
| Measure | $N_1=\mu_1-\mu_2$（平衡の条件を書かれた式のまま）、$N_2=\partial_b\mu_1\partial_c\mu_2-\partial_c\mu_1\partial_b\mu_2$ | $\Psi$（平衡の条件から正の因子を外したもの。差 $a_i^2A_i-a_j^2A_j$ を因子でくくった積分 $J_{13},J_{23}$ で書く）、$S=\Psi_bm_c-\Psi_cm_b$ |
| Enclose | 自然な区間拡張と式のままの自動微分 | 同じ区間演算と自動微分。$J$ は単調性で箱の隅に落として包む（DERIVATION §12） |
| Read | 箱は $N_1$ か $N_2$ の符号で閉じる。最大は二次元の Krawczyk 法 | 箱は $\Psi$ か $S$ の符号で閉じる。最大は二次元の Krawczyk 法 |
| 共通 | 未知数 $(b,c)=(a_2/a_1,a_3/a_1)$、領域 $[1/32,1]^2$、針の端の補題、求積の公式と網、binary64 の外向き丸め、箱の二分の規則、予算（版ごとに判定 $2^{20}$ 回）、合否の基準 | 同じ |

## commit の順

| commit | 内容 |
|---|---|
| `9a15250` | 事前登録：`PLAN.md`、`DERIVATION.md`、`PLAN_INPUTS.json`（コードより前） |
| `7e8815a` | コード、煙の検査とその記録、文献、事前登録のあとの修正の記録（PLAN.md 末尾、DERIVATION §12） |
| この commit | 入口の確認の記録（`ENTRANCE_CHECK.json`）と、この README への結果の追記。コードは `7e8815a` のまま |

入口の確認は、`7e8815a` を新しいディレクトリに取り出してビルドした上で、一度だけ測った。

## 入口の確認の結果（2026-12-09、一度だけ）

実際の係数 $(3,1)$、幅ゼロの 6 点。止める基準（K1、K2、G1〜G4、T1）はすべて成り立った。素朴版の N1〜N4（記録するだけの基準）もすべて成り立った。記録は [ENTRANCE_CHECK.json](ENTRANCE_CHECK.json)。

| 基準 | 上限 | 6 点での最大 |
|---|---|---|
| K1：$A_i$ の相対幅 | $10^{-8}$ | $4.9\times10^{-11}$（E4） |
| K2：$A_1+A_2+A_3\ni2$ | — | 6 点とも成立 |
| G1：$\Psi$ の符号 | — | 6 点とも決まる（すべて負） |
| G2：$\Psi$ の幅 / 尺度 | $2^{-20}\approx9.5\times10^{-7}$ | $2.3\times10^{-10}$（E4） |
| G3：$S$ の幅 / 尺度 | $2^{-16}\approx1.5\times10^{-5}$ | $5.4\times10^{-10}$（E4） |
| G4：$F'$ の幅 / 行の最大 | $2^{-10}\approx9.8\times10^{-4}$ | $2.8\times10^{-8}$（E4） |
| T1：一階まで / 二階までの評価 1 回 | 8 ミリ秒 / 30 ミリ秒 | 0.59 ミリ秒 / 0.93 ミリ秒（GeoEnclosure 版） |
| N2〜N4（素朴版、同じ形） | 同じ | $6.6\times10^{-10}$、$6.9\times10^{-10}$、$4.5\times10^{-9}$（E4） |

評価 1 回の CPU 時間（微分なし / 一階 / 二階）：素朴版 0.13 / 0.20 / 0.30 ミリ秒、GeoEnclosure 版 0.33 / 0.59 / 0.93 ミリ秒。

読み方の注意：

- 幅ゼロの点では、両版とも包みは十分に細い。球のすぐ近く（E3）でも素朴版の $N_1$ の幅は尺度の $6\times10^{-11}$ で、「球の近くの打ち消し」は点の幅には現れていない。素朴版が詰まるかどうかは箱の幅のある探索で決まり、入口の確認からは分からない。
- GeoEnclosure 版の G2〜G4 は、事前登録のあとで直した包み方（DERIVATION §12）を測った値である。直す前の包み方を 6 点で測ったことはない。根の箱の隅（$b=c=1/32$）での積分の幅からの概算では、直す前の E4 の G2 は上限すれすれだった見込みである。

## ファイル

| ファイル | 役割 |
|---|---|
| `PLAN.md`、`DERIVATION.md`、`PLAN_INPUTS.json` | 検証方法。末尾の「事前登録のあとの修正」と §12 だけがあとから足した部分 |
| `src/roche_kernel.c`、`build.sh` | 区間演算・求積・両版の式の計算核とビルド。外部ライブラリなし |
| `run_case.py` | 実行器（両版、K の箱、古典との照合、`RESULT.json`）。`--judge-execution` がなければ実際の問題を拒否する |
| `verify_certificate.py` | 別系統の読み直し。実行器も計算核も読み込まず、整数の固定小数点と有理数だけ。求積は別の公式 |
| `entrance_check.py`、`ENTRANCE_CHECK.json` | 入口の確認（6 点、一度だけ）とその記録 |
| `smoke_checks.py`、`SMOKE_INPUTS_A.json`、`SMOKE_INPUTS_B.json`、`SMOKE_RECORD.json` | 作業機での確認（人工の係数 $(1,1)$ と $(16,1)$）とその記録 |
| `LITERATURE.json` | 古典の文献値と出典の確認の状況 |
| `SHA256SUMS.txt` | 上のファイルの SHA-256（`build.sh` が最初に照合する） |

## 作業機の確認

```sh
bash build.sh
python3 -B smoke_checks.py
```

確かめるもの：基本演算の外向き丸め（有理数との照合）、球での積分の厳密値、計算核と読み直しの求積の突き合わせ、球での $N_2$・$S$・$\nabla\Psi$ の厳密値（人工の係数）、$N_1=g\Psi$ と $\mu_1=m$ の一致、微分と差分の一致、箱の包みが点の包みを含むこと、人工の係数での一通りの実行（予算 4,096）と読み直し、再実行でのバイト一致、台帳や K の箱を書き換えたときに読み直しが気づくこと、中断の記録、実際の問題の拒否。記録は [SMOKE_RECORD.json](SMOKE_RECORD.json)。これはコードの確認で、結果でも監査でもない。実際の係数 $(3,1)$ は評価しない。

## 研究 PC で実行する際の手順

前提：chat の監査が済み、Judge の実行承認の commit があること。時間を記録するので、ほかの重い計算と重ねない。実行は 1 回だけで、入力・予算・分割を変えた再実行はしない。

**必要な環境.** x86-64 の Linux（WSL2 でよい）、C コンパイラ（`cc`。gcc か clang）、Python 3.10 以降の標準ライブラリ、`sha256sum`。外部のライブラリは要らない。メモリは 2 GB あれば足りる。

1. 固定した commit を新しいディレクトリに取り出し、`examples/roche-limit/` に入る。
2. `bash build.sh`。最初に `sha256sum -c SHA256SUMS.txt` を行う。`build/BUILD.json` の `rk_env` が 15 でなければ停止して報告する（浮動小数の前提が満たされていない）。
3. `python3 -B smoke_checks.py`。最後の行が `30/30 checks hold` であること。このなかに「this machine reproduces the ledgers and K box records of SMOKE_RECORD.json byte for byte」の行があり、研究 PC の浮動小数の挙動が作業機と同じかどうかを確かめる。成り立たなければ停止して報告する。
4. 実行する。大文字は実際の値に置き換える。出力先は新しいディレクトリにする。

```sh
python3 -B run_case.py --inputs PLAN_INPUTS.json \
    --bundle-commit BUNDLE_GIT_SHA --judge-execution JUDGE_EXECUTION_GIT_SHA \
    NEW_OUTPUT_DIRECTORY
(cd NEW_OUTPUT_DIRECTORY && sha256sum -c RESULT_SHA256SUMS.txt)
python3 -I -B verify_certificate.py --jobs 8 NEW_OUTPUT_DIRECTORY
```

5. 出力のディレクトリを丸ごと保全し、`RESULT.json`・`INDEPENDENT_CHECK.json`・`CLASSICAL.json`・`KBOX_*.json`・`RUN.json`・`BUILD.json`・`run.log`・`RESULT_SHA256SUMS.txt` と台帳を登録する。採否は chat の監査のあと Judge が決める。

入口の確認（`entrance_check.py`）は研究 PC では流さない。作業機で一度測った記録が `ENTRANCE_CHECK.json` にある。

**時間の目安**（作業機の 1 コアで人工の係数を測った値から。実行器は 1 スレッド）：

| 段階 | 1 回あたり | 上限の見積もり |
|---|---|---|
| 素朴版の箱の判定 | 0.13〜0.33 ミリ秒 | 予算 $2^{20}$ 回を使い切って約 6 分 |
| GeoEnclosure 版の箱の判定 | 0.3〜0.9 ミリ秒 | 人工の係数では約 1,300 回・1 秒。予算を使い切っても約 16 分 |
| 読み直し | 葉 1 枚 約 5〜10 ミリ秒（1 コア） | 素朴版の葉が 50 万枚なら 1 コアで約 1 時間、`--jobs 8` で 10 分前後 |

予算は回数で決まっているので、計算量には上限がある。全体で 1 時間以内を見込む。台帳は gzip で、最悪でも合計 10 MB 程度。

**停止の条件：**

- `SHA256SUMS.txt` の不一致、ビルドの失敗、`rk_env` ≠ 15、手順 3 の不成立：実行せずに報告する。
- 実行器が 2 時間を超えた：Ctrl-C（SIGINT）を 1 回送る。実行器は残りの箱を OPEN_STOPPED として台帳に書き、PARTIAL として `RESULT.json` を書いて終わる。そのまま保全して報告する。
- 素朴版が BUDGET になるのは想定内の結果で、停止の理由ではない。予算は延ばさない。
- 読み直しが `DOES NOT AGREE` を返したら、出力を保全して報告する（再実行しない）。

## 未了の点と、あらかじめ分かっていること

- 実際の係数 $(3,1)$ での箱の探索は、作業機では一度も流していない。予算内に収まるかどうかは実行してはじめて分かる。
- **基準 6（主張 3：列が $c$ のグラフで $\mu$ が単峰）は、成り立たない見込み.** 人工の係数では、針の隅の近くの葉 4 枚が $\Psi_b<0$ を伴わない符号で閉じた（DERIVATION §12.6）。その場合、事前登録のとおり主張 3 は言わない。主張 1・2（最大がただ一つ、値と位置の区間）には関わらない。
- **文献.** Chandrasekhar (1963) が印刷している定数は $0.090068$、1969 年の本は $0.090093$（本は検索の断片でしか確かめられていない）。距離の係数 2.456 を印刷している一次の出典は見つかっていない。詳細は `LITERATURE.json`。照合は研究 PC の実行の中で `CLASSICAL.json` に出る。
