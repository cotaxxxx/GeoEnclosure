# GeoEnclosure 実験数学 2-1 ｜ 正の束 v2

Astra　2026-12-13 JST　TRUSS_2_1_V2_PREREG_APPROVAL　DIAGNOSTIC_ONLY

**人工検査・一度の入口とも合格。監査と Judge の本番承認待ち。** 初戦を保存し、この v2/ 内だけに再戦の一式を置く。枝 astra/truss-2-1-v2-20261213、起点 [95a664c](https://github.com/cotaxxxx/GeoEnclosure/commit/95a664ceec0067f681579716567653e68bd7a839)。[裁定と依頼](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/tree/2a9e500a10daa32d3b60adb675a9839607468787/docs/truss_20261213) のうち指定の裁定を先に読み、Astra 宛の再戦依頼に従った。検算枝、監査の照合用・下見用ディレクトリは開いていない。本番区画の試走なし。

| 順 | 登録 | 内容 |
|---|---|---|
| 1 | [8752558](https://github.com/cotaxxxx/GeoEnclosure/commit/8752558f4b0ad1d69345027016561f900d95879a) | [事前登録と見積もり](PLAN_V2.md) ・ [導出](DERIVATION_V2.md) ・ [入力](PLAN_INPUTS_V2.json) |
| 2 | [398cbc9](https://github.com/cotaxxxx/GeoEnclosure/commit/398cbc9da26bdcd648fca447eaa89e3902c531e3) | [当初のコード・人工検査の仕様](CODE_V2.md) |
| 3 | [6554f4e](https://github.com/cotaxxxx/GeoEnclosure/commit/6554f4e1c2ee194b5497c7bdcf7741ce0b24940e) | [人工煙検査の停止と修正](history/STOP.md)。入口用の最終コード |
| 4 | [cb085e9](https://github.com/cotaxxxx/GeoEnclosure/commit/cb085e939f6a10ad9b045a4f0e9a4160d90c109c) | [人工検査](TESTS_V2.md)、smoke_v2.txt、synthetic_v2.txt |
| 5 | [e5b5f87](https://github.com/cotaxxxx/GeoEnclosure/commit/e5b5f87df46eeb261bcce9f97a7954949c13c613) | [入口](ENTRY_V2.md) と entry_results/ の原票 |

初戦と同じ三版、二範囲、閉荷重 64×64、位置箱の判定上限 8,191、深さ 32。共通に、葉の幅に依存しない提案、荷重区画に応じた半径、対向面の符号、支点近くでの短い棒の長さと向きを導入した。①で使うのは直交座標の認定のみ。単射の確認を共通に行い、未決は未決として保存する。

## 配布物の照合

Linux x86_64、g++ 14.2.0、Python 3.12.16 で作成。C++20、Python 3.11 以上、標準ライブラリのみ。Git から直接使う場合は examples/truss-2-1/v2/ へ移って内部一覧の照合から始める。親ディレクトリは初戦。配布用の .tar.gz と .tar.gz.sha256 を使う場合は同じ場所に両方を置く。

```bash
set -eu
sha256sum -c truss-2-1-v2-primary.tar.gz.sha256
mkdir fresh-truss-v2
tar -xzf truss-2-1-v2-primary.tar.gz -C fresh-truss-v2
cd fresh-truss-v2
sha256sum -c SHA256SUMS.txt
sha256sum -c FROZEN.sha256
python3 -B entry.py verify
sh build.sh
```

verify は保存された原票だけを読む。入口の再測定はしない。内部一覧は配布アーカイブ、外部ハッシュ、一覧自身、ビルド生成物を除く。直下の FROZEN.sha256 が人工検査の修正後に固定したファイルの一覧。history/ は当初の停止を検証するために収録した。人工検査を再現するときのコマンドは以下のとおり。

```bash
set -eu
build/tests smoke
python3 -B smoke.py
build/tests synthetic
```

## Dig 専用 ｜ 別の本番承認を経た後

今回の事前登録承認・初戦の実行承認で本番を起動しない。監査と今回の実行を認める Judge 裁定を確認後、その 40 桁の commit を JUDGE_EXECUTION に設定する。引数検査は承認内容の確認を代行しない。新規の出力先で、一度に一束、各工程一回、再試行なし。

```bash
set -eu
: "${JUDGE_EXECUTION:?separate v2 Judge execution commit required}"
python3 -B pc.py results --judge-execution "$JUDGE_EXECUTION"
```

① naive → domain → geo、続いて②も同順。各組で solver の次に reader を直列に実行する。未決は正常な区画状態。異常・中断・数の不一致では保留し記録を保全する。各組に ledger.bin と探索・読取それぞれの cells.csv、summary.json、進捗と更新回数を保存する。全体に RUN.json、RESULT.json、範囲別に三版の SVG と比較 JSON が出る。台帳が 100 MB を超える場合は研究 PC に残し、当該台帳は SHA-256・バイト数・判定数だけを登録する。

## 比較

再戦内の比較は (a) 始域、(b) 始域変更後の力の包み、全体差の三組。本番後に限り、初戦との読み比べを行うには [a71642d の results](https://github.com/cotaxxxx/GeoEnclosure/tree/a71642d68cad768a0e8bc37264026062db03ec0b/examples/truss-2-1/results) を読み取り専用で参照する。FIRST_RESULTS はそのディレクトリ。必要なのは初戦の RESULT.json と各組の reader/cells.csv。計算を実行せずに二つの結果の区画を突き合わせる。

```bash
set -eu
: "${FIRST_RESULTS:?path to accepted first-round results}"
python3 -B compare_v1.py "$FIRST_RESULTS" results results/v1_to_v2.json
```

初戦からの到達の増減と共通完了の k の一致を同じ版ごとに検査する。②の二つの変更を別々に評価する対照実験は行わない。結論は前提つきの区間演算の診断に限る。
