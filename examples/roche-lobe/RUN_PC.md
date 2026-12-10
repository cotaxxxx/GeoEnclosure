# Dig 用　実例4の独立検算

Linux、GNU coreutils、Python 3.10 以上の標準ライブラリを使う。第三者パッケージは不要。実行前に、正の束の固定と監査、本束の監査、Judge がこの archive の研究 PC 実行を承認した記録を照合する。事前登録の承認名と研究 PC の実行承認は別に記録する。

## 束・人工試験・保存した入口

外側の archive と .sha256 を新しいディレクトリに置く。下記の verify は保存した原票だけを読む。入口の再測定はしない。

```sh
set -eu
sha256sum -c roche-lobe-check.tar.gz.sha256
tar -xzf roche-lobe-check.tar.gz
cd roche-lobe-check
sha256sum --quiet -c SHA256SUMS.txt
sha256sum --quiet -c FROZEN.sha256
env --default-signal=INT python3 -B synthetic.py ../lobe_synthetic.json
cmp synthetic_results.json ../lobe_synthetic.json
env --default-signal=INT python3 -B entry.py verify
```

前提照合が失敗した場合と入口が STOP の場合は、失敗を記録してここで終了する。

## 本計算（実行承認後に各系1回）

ROCHE_LOBE_EXECUTION_APPROVAL に実行を承認した記録の40桁の commit を入れ、各コマンドの出力・終了状態を記録する。出力先は新しいディレクトリを使う。

```sh
env --default-signal=INT python3 -B solver.py ../lobe_solver --execution-approval "${ROCHE_LOBE_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B reader.py ../lobe_solver ../lobe_reader
```

solver が停止しても、台帳と結果があればそのまま reader に渡す。台帳は1行ごとに保存し、未決・中断・例外を含む状態を結果 JSON に残す。強制終了で要約ができなかった場合も途中までのファイルを登録する。再試行はしない。両ディレクトリの identity.json、ledger.jsonl、result.json、各 SHA-256 を登録し、束の commit・archive の SHA-256・実行承認・機種・OS・Python 版・時計・開始終了・各終了コードを添える。証拠の格 DIAGNOSTIC_ONLY。
