# 等質量1+4　研究 PC の手順
GNU/Linux・GNU coreutils、Python 3.10以降、mpmath、NumPy。入口実測環境は entry_results/identity.json。研究 PC は監査と別の Judge 実行承認後に使用し、同時には一束のみ。まず新しい空の場所に本アーカイブと外側の SHA-256 を置く。

```sh
sha256sum -c coorbital-n4-primary.tar.gz.sha256
tar xzf coorbital-n4-primary.tar.gz
cd coorbital-n4-primary
export OPENBLAS_NUM_THREADS=1
sha256sum --quiet -c SHA256SUMS.txt
sha256sum --quiet -c FROZEN.sha256
env --default-signal=INT python3 -B synthetic.py ../n4_synthetic
cmp synthetic_results/results.json ../n4_synthetic/results.json
cmp synthetic_results/ledger.jsonl.gz ../n4_synthetic/ledger.jsonl.gz
env --default-signal=INT python3 -B entry.py verify
```

入口原票の verify は保存値から判定を復元する。測定用の measure / worker は再実行しない。入口が STOP の場合は本番には進まない。FROZEN.sha256 は計画・実装・手順の同一性、SHA256SUMS.txt はそのマニフェスト、人工試験、入口原票と報告を含む配布物の同一性を示す。固有の出力先にある既存記録は上書きしない。

## 本番各段
承認された実行 commit の40桁を COORBITAL_N4_EXECUTION_APPROVAL に設定する。次の順に、一段一回で各終了コードを保存する。素朴版が未完なら未完の台帳をそのまま読み直し、Geo 版も既定どおり実行する。再試行しない。

```sh
env --default-signal=INT python3 -B execute.py solver naive ../n4_naive --execution-approval "${COORBITAL_N4_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B execute.py reader naive ../n4_naive_reader --source ../n4_naive --execution-approval "${COORBITAL_N4_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B execute.py solver geo ../n4_geo --execution-approval "${COORBITAL_N4_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B execute.py reader geo ../n4_geo_reader --source ../n4_geo --execution-approval "${COORBITAL_N4_EXECUTION_APPROVAL:?}"
```

各出力先の identity.json、result.json と圧縮台帳を保管する。trial 行は候補クラス E3/E1/E2 の存在・一意性の試行。整数値は2⁴⁸で割って読む。node は chart と二分の左右を表す path を持ち、SPLIT は両子が必要。NO・OUT はその許容部分に解がないことを表す。類名の葉は中に解があればそれが指定した類に限られるという意味で、葉の枚数を個数には使わない。未完の部分木は pending に記録される。reader は数表や solver の包囲で絞らずに計算し、reader.jsonl.gz に葉の結果・追加二分を残す。
