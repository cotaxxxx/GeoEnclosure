# 改訂束の照合と研究 PC での起動

2026-12-10 JST。入口判定修正の承認は LENS_CHECK_ENTRY_AMENDMENT_APPROVAL。旧 RUN_PC.md は旧束の固定記録である。改訂束を使う場合は本手順を用いる。

## 束・原票・人工試験の照合

GNU coreutils、Python 3.10 以上、SymPy 1.14.0 を使用する。改訂 archive と外側の照合用ファイルを同じディレクトリに置いて実行する。

```sh
set -eu
sha256sum -c lens-image-count-check-entry-amended.tar.gz.sha256
tar -xzf lens-image-count-check-entry-amended.tar.gz
cd lens-image-count-check-entry-amended
sha256sum --quiet -c SHA256SUMS.txt
sha256sum --quiet -c FROZEN.sha256
sha256sum --quiet -c AMENDMENT.sha256
sha256sum -c lens-image-count-check.tar.gz.sha256
python3 -c 'import sympy; assert sympy.__version__ == "1.14.0"'
env --default-signal=INT python3 -B entry.py verify entry_results
env --default-signal=INT python3 -B entry_amended.py
env --default-signal=INT python3 -B synthetic_entry_amendment.py ../lens_synthetic_amended
cmp entry_amendment/synthetic/campaign.json ../lens_synthetic_amended/campaign.json
cmp entry_amendment/synthetic/gate_tests.json ../lens_synthetic_amended/gate_tests.json
```

二つの入口コマンドは保存済みの原票を読む。期待する順は旧版 STOP（4/7）、修正版 PASS（7/7）。後者は同じ原票で旧版・修正版を再判定し、両方を保存した entry_amendment/assessment.json と照合する。保管済みの入口は再測定しない。人工試験の出力先には新しいディレクトリ名を使う。

## 研究 PC の実行承認を得た後

chat による本修正の監査、正の束の固定と監査、Judge の別途の実行承認がそろってから Dig が各系1回実行する。LENS_EXECUTION_APPROVAL に、この改訂束の本計算を承認した記録の40桁の commit を設定する。solver_amended.py は solver.py の入口判定の import 先だけを変更したもの。reader は元の reader.py を用いる。

```sh
env --default-signal=INT python3 -B solver_amended.py ../lens_solver --execution-approval "${LENS_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B reader.py ../lens_solver ../lens_reader
```

研究 PC では新しい出力先を使う。上記2コマンドの出力と終了コードをそれぞれ記録する。solver が停止しても台帳と結果があればそのまま reader へ渡す。採録するファイル、未決や中断の扱いは RUN_PC.md の「登録するもの」に従い、改訂束と入口の両判定も記録する。証拠の格は DIAGNOSTIC_ONLY。
