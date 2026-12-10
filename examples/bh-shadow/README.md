# 実例 5：ブラックホールの影（Kerr、赤道面の遠方の観測者）

状態：**DIAGNOSTIC_ONLY**。作った者の束で、監査ではない。実際の問題（q = 0）は、入口の確認（13 個の区画）を除いて、まだ流していない。

## 先に読むこと

1. **主張は紙の上で全部閉じる**（`DERIVATION.md` §2〜§4）。計算でしか言えない所はない。この束の計算は、紙の結論を別の道でなぞることと、判定回数の比較のためのもの。
2. **裁定の文は直線 aα = −2r₊（a > 0）の上で成り立たない。** そこでは外側の根の 1 個がちょうど r₊ にあり、開区間 (r₊, ∞) の根は 1 個。閉区間 [r₊, ∞) なら、縁の上を除くすべての点で「内側 0、外側 2」。主張を閉区間にする案を `PLAN.md` §2 に書いた。
3. 計算の範囲：a ∈ [0, 1023/1024]、α ∈ [−8, 8]、β ∈ [0, 8]、縁の帯 |β² − m| ≤ 1/2 を除く。

## 中身

| ファイル | 内容 |
|---|---|
| `PLAN.md`、`DERIVATION.md`、`PLAN_INPUTS.json` | 事前登録（コードより前の commit） |
| `src/shadow_kernel.c` | 区間演算の核。素朴版 `sk_naive`、GeoEnclosure 版 `sk_ge` |
| `run_case.py` | 走らせる側。箱の二分、台帳、合否 |
| `verify_certificate.py` | 読み直し（核を使わない、整数の区間、自分で二分） |
| `smoke_checks.py`、`SMOKE_RECORD.json` | 煙の検査（人工の問題だけ） |
| `trial_runs.py`、`TRIAL_RECORD.json` | 人工の問題 A、B での試し実行 |
| `entrance_check.py`、`ENTRANCE_CHECK.json` | 入口の確認（一度だけ。コードの commit の後に追加） |
| `LITERATURE.json` | 文献。読み方の区別つき |
| `build.sh`、`SHA256SUMS.txt` | ビルドと束の指紋 |

## 版

- `naive`：R、ξ(r)、η(r)、r₊ を書かれた式のまま使い、(a, α, β) の箱を二分する。縁の側は ξ(r) = −α を囲んで η(r) と β² を比べ、個数は r を刻んで R と R′ の符号で数える。
- `ge`：(a, α) の列だけを二分する。R が η について 1 次であること、縁が F = g²/Δ の最小であること、1/a のない形（P、K_c）、平均値の形を使う。個数は `DERIVATION.md` §2 の増減から出す。

葉：IN（[r₊, ∞) の根 0 個）、OUT（2 個）、BAND（帯の中、主張なし）。
合否：COVERED／BUDGET／UNRESOLVED／MISMATCH／INCONSISTENT／PARTIAL。読み直し：AGREES／NOT_ALL_READ／INCONSISTENT。

判定回数の上限は箱の途中では切らない所がある（素朴版の「縁の側」の手順、GeoEnclosure 版の列 1 つ）。上限を超える分は 1 箱分（1024 回）未満。

## 研究 PC での手順（Judge の承認の後、Dig が一度だけ。束は 1 つずつ）

```
git clone https://github.com/cotaxxxx/GeoEnclosure && cd GeoEnclosure
git checkout <入口の確認の commit>
cd examples/bh-shadow
sha256sum SHA256SUMS.txt          # 報告の値と比べる
./build.sh                        # sk_env = 15 を確かめる
python3 -B smoke_checks.py /tmp/bh_smoke /tmp/bh_smoke.json      # 35 of 35
env --default-signal=INT python3 -B run_case.py --problem real \
    --bundle-commit <commit> --judge-execution <実行の承認名> <出力先>
python3 -B verify_certificate.py --problem real --jobs <数> <出力先>/LEDGER_ge.jsonl.gz <出力先>/VERIFY_ge.json
python3 -B verify_certificate.py --problem real --jobs <数> <出力先>/LEDGER_naive.jsonl.gz <出力先>/VERIFY_naive.json
```

- 両方の版が同じ条件（上限 2²⁶ 回）で順に流れる。止めるときは SIGINT を 1 回。箱を読み終えて台帳を閉じ、PARTIAL になる。
- 返すもの：出力先の全部（`RESULT.json`、`RUN.json`、`run.log`、台帳、`BUILD.json`、`INPUTS.json`、`RESULT_SHA256SUMS.txt`）と `VERIFY_*.json`。
- 見込み（人工の問題からの類推。実際の問題では測っていない）：`ge` は数百万回で COVERED、`naive` は BUDGET。時間は合わせて数分、読み直しは数分。

## 示さないこと

- 計算は新しいことを示していない。個数の定理は紙で閉じている。
- 縁の上（重根）、帯の中、a = 1、a > 1023/1024（計算）、赤道面以外の観測者、明るさ。
- 素朴版との差は「紙の構造を使うかどうか」の差で、同じ構造を使う別の実装との比較ではない。β を二分しない素朴版は作っていない。
- 人工の問題が実際の問題に変数の取り替えで移らないことの証明はない。
- 文献の原典（Bardeen 1973 ほか）は未確認（`LITERATURE.json`）。
