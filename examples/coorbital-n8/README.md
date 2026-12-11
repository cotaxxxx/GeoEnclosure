# GeoEnclosure　等質量 1+8　候補なしの正の束

**入口 12/12 PASS。本番は未実行、監査・Judge 実行承認待ち。** DIAGNOSTIC_ONLY。
Geo 版は Huangfu–Meng 定理 1.1 に依存し、V と E の二地図を使う。両版とも命題 4.4 の下界を 1/4096 周に弱める。

文献は LITERATURE.json、固定条件は PLAN.md・DERIVATION.md・PLAN_INPUTS.json、人工入力は CODE_NOTES.md、入口は REPORT.md と entry_results/。数値候補も類の目標数も持たず、空の集合から始める。正多角形は入口だけに用いた。

## 配布と検証

ブランチ `astra/coorbital-n8-20261212` の `examples/coorbital-n8/` にある coorbital-n8-primary.tar.gz と .sha256 を同じ場所に置き、下記の順に検証する。Git から直接使う場合は当該ディレクトリへ移り、内部の SHA256SUMS.txt の照合から開始できる。Python 3.12、requirements.txt のバージョンを使う。

```bash
set -eu
sha256sum -c coorbital-n8-primary.tar.gz.sha256
mkdir fresh-n8
tar -xzf coorbital-n8-primary.tar.gz -C fresh-n8
cd fresh-n8
sha256sum -c SHA256SUMS.txt
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B entry.py verify
```

verify は原票の再判定のみ。measure の再実行は禁止。FROZEN.sha256 はコード時点の内容、SHA256SUMS.txt は入口・報告まで含むファイル一覧。アーカイブとその外部ハッシュは一覧の外に置く。

## 研究 PC の手順

別の Judge 実行裁定を担当者が読み、指定された順番で一度に一束だけ扱う。JUDGE_EXECUTION に実行裁定の 40 桁 commit を設定する。引数の形式確認は承認内容の照合を代行しない。各工程は一度だけ。研究 PC の新規出力先で順に行い、他の束を並行起動しない。

```bash
set -eu
: "${JUDGE_EXECUTION:?Judge execution commit required}"
mkdir results
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n8_pc_runner.py solver naive results/naive --judge-execution "$JUDGE_EXECUTION"
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n8_pc_runner.py reader naive results/naive_reader --source results/naive --judge-execution "$JUDGE_EXECUTION"
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n8_pc_runner.py solver geo results/geo --judge-execution "$JUDGE_EXECUTION"
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n8_pc_runner.py reader geo results/geo_reader --source results/geo --judge-execution "$JUDGE_EXECUTION"
```

BUDGET、UNRESOLVED、PARTIAL_VERIFIED は総数を伴わない停止記録で、後続の承認済み工程に進めるよう終了値 0 とした。異常・中断時は原票を保全し、再試行や設定の変更を行わない。COVERED と VERIFIED の組でのみ、適用範囲内で reader の count を使う。各 result.json に台帳の SHA-256・バイト数・行数を記録する。100 MB 超の台帳は研究 PC に残し、Git に載せるのはこの台帳については三つのメタデータだけとする。
