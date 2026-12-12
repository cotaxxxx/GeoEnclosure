# GeoEnclosure 実験数学 2-1 ｜ 二自由度トラスの正の束

Astra · 2026-12-13 JST · TRUSS_2_1_PRIMARY_PREREG_APPROVAL · DIAGNOSTIC_ONLY

**監査待ち。本番未実行。** 入口の測定は一回、初回読取停止、同じ原票の再読合格。入口の扱いを含め監査・Judge の判断を要する。再測定しない。

[裁定](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/c9cd52c8c1015b1d5db9be511b0622d15347628e/docs/truss_20261213/JUDGE_RULING_EXPERIMENT_2_1_SCOPE_ROLES_20261213.md) ・ [依頼](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/c9cd52c8c1015b1d5db9be511b0622d15347628e/docs/truss_20261213/REQUEST_ASTRA_TRUSS_2_1_PRIMARY_20261213.md)
枝 astra/truss-2-1-20261213、examples/truss-2-1/。事前の解の候補・個数の入力なし。監査の下見、検算枝を閲覧していない。

| 登録 | 記録 |
|---|---|
| [文献](https://github.com/cotaxxxx/GeoEnclosure/commit/2887c845520b476566774ce3f3365780e8105426) | LITERATURE.md に検索範囲・申告 |
| [事前登録](https://github.com/cotaxxxx/GeoEnclosure/commit/b5e92018fdce8bda19d8d8c1d2ebbcf7b20b4ec5) | PLAN.md、DERIVATION.md、PLAN_INPUTS.json に見積もりと判定規則 |
| [コード](https://github.com/cotaxxxx/GeoEnclosure/commit/bed4c6d3f5828286491513fc5fbc68d40697e205) | CODE_NOTES.md、smoke_results.txt、synthetic_results.txt |
| [入口原票](https://github.com/cotaxxxx/GeoEnclosure/commit/adffea1b32ad17996ccb111696dd12a3b91e1a07) | ENTRY_STOP.md、entry_results/ の原票と停止記録 |
| [再読](https://github.com/cotaxxxx/GeoEnclosure/commit/1d89e0cbc9cab85ad547246d95d82b60d522cb7b) | REPORT.md、原版 original/、読取差分、原票に対応する result.json |

## 配布物の照合

Linux x86_64、g++ 14.2.0、Python 3.12.16 で作成。Python は標準ライブラリのみ。Git から直接使う場合は examples/truss-2-1 へ移り、内部の SHA256SUMS.txt から確認する。アーカイブを使う場合は .tar.gz と .tar.gz.sha256 を同じ場所に置く。

```bash
set -eu
sha256sum -c truss-2-1-primary.tar.gz.sha256
mkdir fresh-truss-2-1
tar -xzf truss-2-1-primary.tar.gz -C fresh-truss-2-1
cd fresh-truss-2-1
sha256sum -c SHA256SUMS.txt
sha256sum -c FROZEN.sha256
python3 -B check_saved.py | cmp - entry_results/result.json
python3 -B entry.py verify
sh build.sh
```

検査は保存された原票を読むだけ。アーカイブ本体と外部ハッシュ、内部一覧自身、ビルド生成物は内部一覧に含めない。FROZEN.sha256 は原版のコードを確認する。修正後の読取コードを含め全体を確認するものが SHA256SUMS.txt。人工検査の手順と台帳形式は CODE_NOTES.md。

## 研究 PC のみ ｜ 別の実行承認後

Dig が監査と Judge の本番裁定を確認してから、一度に一束、各工程一度、再試行なし。上の照合・ビルド後、新規の出力先を指定する。JUDGE_EXECUTION は本番実行を認める裁定の 40 桁 commit。引数形式の検査は裁定内容を読む作業を代替しない。今回の事前登録承認で起動してはならない。

```bash
set -eu
: "${JUDGE_EXECUTION:?separate Judge execution commit required}"
python3 -B pc.py results --judge-execution "$JUDGE_EXECUTION"
```

①素朴 → ①Geo → ②素朴 → ②Geo。各回 solver の後に reader を直列で走らせる。出力先が既存なら起動しない。中断・異常時は残った記録を保全し停止。未決は正常な区画状態。実行後は各組の ledger.bin、索引 cells.csv、summary.json、進捗、比較 JSON、両版を並べた範囲別 SVG、RUN.json と RESULT.json を確認する。結果の比較は総判定数に加えて数えた区画の重なりと未決の内訳で行う。100 MB を超える台帳は研究 PC に残し、台帳についてはハッシュ・バイト数・判定数のみを登録する。研究目的の区間演算の診断であり、構造設計の安全評価には使用しない。
