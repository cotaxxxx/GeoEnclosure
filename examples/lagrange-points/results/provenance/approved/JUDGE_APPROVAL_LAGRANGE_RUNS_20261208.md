# Judge 承認：ラグランジュ点の二つの束を研究 PC で流す（2026-12-08）

記録：Claude（通常監査）。Judge（古田勝士）がボタンで承認した。**この記録を加えた commit が、二つの束の実行承認の ID である。**

研究 PC の順番（Judge 裁定）：**① ラグランジュ点の正の束 → ② 三軸の E4（bg-triaxial-family の別の承認）→ ③ ラグランジュ点の検算の束。** 同時には流さない。前のものが終わり、結果を登録してから次を始める。

証拠の等級は DIAGNOSTIC_ONLY。どれも一回だけ流す。入力・予算・分割を変えた再実行はしない。

## ① 正の束（Claude Code）

- 束：GeoEnclosure の枝 `claude-code/lagrange-points-20261208`、commit `803a235412cf129f972c2913f4c5abed9ec149a6`、`examples/lagrange-points/`。
- chat の監査：`dd6cfc70af77c52635717664e3107b0a55c575da`（逸脱の扱いは `d1ca564`）。
- 手順：束の `README.md`「研究 PC で実行する際の手順」1〜5 のとおり。`--bundle-commit` は上の束の commit、`--judge-execution` はこの承認の commit。
- **手順 3 の読み替え（chat の監査 `dd6cfc7` §3 による）：** 「digest of ledgers and tubes」は gzip の実装に依存し、機械が違うと一致しないことがある。そこで停止の条件を次に替える。
  - `smoke checks: all ok` が出ること。
  - HIGH・LOW の naive・ge の 4 行で、status・tests・tube segments・leaves・excluded・open boxes・open tube intervals・max depth が `SMOKE_CHECKS.txt` と一致すること（cpu の秒数は除く）。
  - この二つが成り立てば、digest が違っても記録して進む。成り立たなければ、実行せずに報告する。
- 停止の条件は README のとおり（3 時間またはメモリ 8 GB で SIGINT を 1 回。PARTIAL として保全）。
- 登録先：GeoEnclosure の新しい枝 `dig/lagrange-points-primary-result-20261208` の `examples/lagrange-points/results/`（出力のディレクトリ全体、`build/`、`run.log`、smoke の出力、開始・終了時刻、終了コード、SHA-256 の一覧）。commit ID を報告する。

## ③ 検算の束（ChatGPT）

- ② の E4 が終わり、結果を登録したあとに始める。
- 束：GeoEnclosure の枝 `chatgpt/lagrange-points-20261208`、commit `3f173e8b8328a6a462a95049be9eff15dd2e1a7b`、`examples/lagrange-points/`。
- chat の監査：`32a8c5ec5c71488709517918525b5351ae656f98`。
- 手順：束の `PC_RUNBOOK.md` のとおり（`run_comparison.py` で naive → geo、そのあと各版の独立検査）。`--chat-audit` は上の監査の commit、`--judge-approval` はこの承認の commit。
- 登録先：GeoEnclosure の新しい枝 `dig/lagrange-points-check-result-20261208`。①の結果の枝や正の束の中身は、この実行の作業先に置かない。

## してはいけないこと

- 二つの束を同時に流すこと、三軸の計算と重ねること。
- 失敗や予算切れのあとに、設定を変えて流し直すこと。素朴版の BUDGET は記録する結果で、停止の理由ではない。
- 束・計画・スクリプトの変更。

## その後

chat が①と③の結果をそれぞれ監査し、二本の結果（5 点の区間・状態）を照合する。採否は Judge が決める。
