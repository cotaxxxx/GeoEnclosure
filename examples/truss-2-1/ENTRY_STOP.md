# 入口の一回の記録 ｜ 測定済み、読取停止

2026-12-13 JST　Astra　TRUSS_2_1_PRIMARY_PREREG_APPROVAL

先行コード bed4c6d3f5828286491513fc5fbc68d40697e205 と作業側 19 ファイルを照合してから、入口の measure を一回だけ実行した。再測定しない。研究 PC・本番荷重格子は未実行。

- FROZEN.sha256 自体の SHA-256 は 74b79d32c5feeee6d8b4a8ef5cd626e8ba90e6add4be5572a7e07e2fb390b367。
- この環境の build/primary の SHA-256 は ed0d530650805552f1876e4ea5f73b537855d96e2dac4b3c39bca8446bb9759c。
- Python 3.12.16、g++ 14.2.0、x86_64。C++ の子プロセスは終了値 0。原票 entry_results/enclosures.json は 1903 bytes、SHA-256 は 03b1615118af72a7152400475a71d7c6eb81e39216e4ec703b0dd552d15d0d84。entry.once は作成済み。子の stderr.log は空。
- 親の entry.py は終了値 1。verify の半径を読む行から rational に入り、Fraction が事前登録の文字列 2^-14 を読めず ValueError。例外は entry_results/FAILED.txt に保存。式の照合ループに達していない。原票は既に閉じて保存済みで、局所証明と全指定点の包みを含む。
- この時点の機械判定は読取停止。後の原票の読取りが成功しても、この終了記録を置き換えない。原票の扱いは監査と Judge に明示する。
