# Dig 用　実例 2 の reader のみを読み直す

今回の対象は実行済みの独立検算結果 `73d5b756fe31c9410c3104e3f466f809c16948ad` にある `examples/roche-limit/results/output/`。入力三本を同じディレクトリに置く。継続順は chat の差分監査、Judge の実行承認、研究 PC で各 reader 一回。Linux、Python 3.10以降。人工試験は NumPy を使う。solver の再起動と入口の再測定は今回の実行範囲外。

### 1　配布物と原票

実行承認で指定された commit の roche-limit-check.tar.gz と .sha256 を空の場所に取り出す。ROCHE_REGISTERED_OUTPUT は既存の三本があるディレクトリの絶対パス、ROCHE_READER_OUTPUT はその外に作る新規ディレクトリの絶対パスとする。

```bash
sha256sum --check roche-limit-check.tar.gz.sha256
tar -xzf roche-limit-check.tar.gz
cd roche-limit-check
sha256sum --quiet --check SHA256SUMS.txt
python3 -B synthetic_campaign_reader1.py
```

二つの reader は同じ原票を読み、次の SHA-256 を照合する。reader0 の実体は同梱の旧束にあり、旧 manifest のまま起動する。入口の旧ハッシュ一覧も同じ旧束に保存した。

| ファイル | SHA-256 |
|---|---|
| identity.json | `6755c61771e3f96fe97660899741e7022ab365e2aeed42271b0f02c0fb77a14b` |
| ledger.jsonl | `8a8276543be40935a1f962755ff167be3adabea820e162b74ce4c4b5b24f92ce` |
| result.json | `3a10c77a8ecba6b3d4678553b1c4c613f210dc235154545c0c351a40f074ac76` |

### 2　研究 PC での一回の起動

```bash
python3 -B run_readers.py "$ROCHE_REGISTERED_OUTPUT" "$ROCHE_READER_OUTPUT"
```

run_readers.py は reader0.py、reader1.py を順に一回ずつ起動し、個別の JSON と comparison.json を新しい出力先に保存する。reader0 は登録時と同じ UNCONFIRMED（終了値2）が見込まれ、それでも reader1 に進む。比較全体の終了値0は旧状態の再現と reader1 の VERIFIED がそろった場合。reader1 が UNCONFIRMED なら理由、元行、最後の子箱、呼出し数、その時点までの覆いを保存する。差分監査で reader1 だけを調べる場合は、別の新規出力ファイルを指定して `python3 -B reader1.py "$ROCHE_REGISTERED_OUTPUT" "$ROCHE_AUDIT_REPORT"`。新 reader の line は JSONL の先頭を1とする物理行、path はその元の葉の中での左右経路であり、X は有理端点である。

二つの個別結果と比較表を一緒に登録し、終了値・実行承認 commit・束の SHA-256 を添える。中断などでファイルが欠けた場合は、存在する出力と欠損を記録し、その回の自動再試行はしない。
