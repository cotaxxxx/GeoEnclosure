# 研究 PC での手順

GNU/Linux、GNU env/coreutils、Python 3.10 以降、mpmath と NumPy。事前登録機の版は entry_results/identity.json に記録する。各浮動小数の逆行列は二進有理数に丸め、区間条件を改めて検査する。OpenBLAS のスレッド数は1とし、同時に一束だけ扱う。

## 配布物と人工記録

空のディレクトリにアーカイブと外側の .sha256 を置く。

```sh
sha256sum -c coorbital-n6-primary.tar.gz.sha256
tar xzf coorbital-n6-primary.tar.gz
cd coorbital-n6-primary
export OPENBLAS_NUM_THREADS=1
sha256sum --quiet -c SHA256SUMS.txt
sha256sum --quiet -c FROZEN.sha256
env --default-signal=INT python3 -B synthetic.py ../artificial
cmp synthetic_results/results.json ../artificial/results.json
cmp synthetic_results/ledger.jsonl.gz ../artificial/ledger.jsonl.gz
env --default-signal=INT python3 -B entry.py verify
```

入口の measure と worker は一回の登録測定用。研究 PC と監査では verify で保存原票を読む。入口 STOP なら研究 PC の本計算に進まない。根箱は一周単位、区間整数の共通分母は 2⁴⁸。各候補の最初に成功した局所箱、その Krawczyk 像と縮小率が入っている。

## 本番

両束の監査と Judge の別の実行承認の後だけ、Dig が COORBITAL_EXECUTION_APPROVAL にその40桁を設定する。下記4段を順に一度ずつ起動し、それぞれ新しい出力先に保存する。素朴版が予算切れになっても記録を読み直し、そのあと Geo 版を実行する。数時間にまたがる場合も段の途中で別の束は起動しない。成功の終了コードは0、未完は2。再試行しない。

```sh
env --default-signal=INT python3 -B execute.py solver naive ../naive --execution-approval "${COORBITAL_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B execute.py reader naive ../naive_reader --source ../naive --execution-approval "${COORBITAL_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B execute.py solver geo ../geo --execution-approval "${COORBITAL_EXECUTION_APPROVAL:?}"
env --default-signal=INT python3 -B execute.py reader geo ../geo_reader --source ../geo --execution-approval "${COORBITAL_EXECUTION_APPROVAL:?}"
```

保存対象は各段の identity.json、result.json と圧縮 JSON Lines の台帳、それぞれの SHA-256。ソースの各 node の path は最長辺二分の左右ビット列。SPLIT は両子を要求、OUT は許容域に解なし、NO は力または区間写像による排除、R/B/C は箱内の解が属し得る類。類を表す葉にも実際には解がない場合があり、葉枚数は解の数に使わない。存在は冒頭の trial の厳密包含が担う。reader は各葉で自分の計算・必要な追加の二分を reader.jsonl.gz に残す。未完の solver の pending は未処理の部分木。reader の未完には個数の結論を付けない。
