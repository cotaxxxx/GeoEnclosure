# Dig 用　独立検算の実行手順

状態は事前登録。chat の監査と Judge の実行承認の後に、研究 PC で一回だけ動かす。実体は Linux、Python 3.10以降、IEEE 754 binary64 の NumPy。作業機の版は entry_results/identity.json。節点表を再生成して照合する場合だけ mpmath を使う。solver は外向き NumPy 求積、reader は追加二分と100ビット整数求積で再読する。二つは有理節点表、幾何入力、68ビットの区間四則を共有する。

1. 報告された commit の roche-limit-check.tar.gz と roche-limit-check.tar.gz.sha256 を入手する。次の操作は新しい空ディレクトリで行う。

```bash
sha256sum --check roche-limit-check.tar.gz.sha256
tar -xzf roche-limit-check.tar.gz
cd roche-limit-check
sha256sum --check --quiet SHA256SUMS.txt
python3 -B synthetic.py
python3 -B synthetic_campaign.py
python3 -B entry.py verify entry_results
```

2. 入口原票は配布物に含まれる。verify は保存した有理端点と費用だけを読む。表示が PASS、全4件 true であることを確認する。Judge の新しい実行承認の40桁 commit を ROCHE_RUN_APPROVAL に、実在しない新規の絶対出力パスを ROCHE_RUN_OUT に設定する。出力先は配布物の外に置く。

```bash
OPENBLAS_NUM_THREADS=1 python3 -B solver.py "$ROCHE_RUN_OUT" --execution-approval "$ROCHE_RUN_APPROVAL"
```

3. COVERED と出たときは独立の読み直しを一回起動する。

```bash
python3 -B reader.py "$ROCHE_RUN_OUT" "$ROCHE_RUN_OUT/reader.json"
```

4. PARTIAL、INVALID、中断では原票をそのまま保存する。完了済みの行は逐次 ledger.jsonl に書く。木は規定の深さ優先順なので、初期64箱と記録された二分で未訪問の領域を復元できる。reader が UNCONFIRMED を返したら両方の原票を残す。計算の続行・やり直しは別裁定。出力登録時に全出力ファイルの SHA-256 とバイト数を保存する。対象は solver と reader の呼出し回数、CPU、木、端の閉鎖、二つの軸比・最大値・距離係数。原票がそろうまでこれらの数値を主張しない。

基準の回数上限は solver 98,304、reader 8,192。8 CPU時間は入口の費用見積もりを採否する基準。これらは二つの実装の和で評価し、研究 PC の実時間は実測して登録する。
