# GeoEnclosure 実験数学 2-1 ｜ 二自由度トラスの正の束

Astra · 2026-12-13 JST · TRUSS_2_1_PRIMARY_PREREG_APPROVAL · DIAGNOSTIC_ONLY

**三版の正の束。追記の監査と Judge の本番承認待ち。本番未実行。**

[裁定 9ed9580](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/9ed9580bed85a36930bb83f796a808cad0d290be/docs/truss_20261213/JUDGE_RULING_EXPERIMENT_2_1_ENTRY_AND_THIRD_VERSION_20261213.md) により、入口は一度だけの測定（原票 03b16151…）、読取停止（adffea1）、同じ原票の再読合格（1d89e0c）を併記して採用。再測定しない。REPORT.md と ENTRY_STOP.md は当時の記録として保存した。

| 設定 | 探し始める範囲 | 直接の力 |
|---|---|---|
| naive | 全荷重に共通 | 棒ごとの伸び × 単位方向の和 |
| domain | 区画別 | naive と同じ |
| geo | domain と同じ | 楕円座標の式と方向余弦の式の共通部分 |

(a) naive → domain で範囲を絞る効果を、(b) domain → geo でその上に力の測り方を変えた効果を読む。[事前登録追記と見積もり](PLAN_ADDENDUM_THIRD_VERSION.md) ・ [試しの結果](THIRD_VERSION_TESTS.md) ・ [コードと台帳](CODE_NOTES.md)。

[裁定](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/c9cd52c8c1015b1d5db9be511b0622d15347628e/docs/truss_20261213/JUDGE_RULING_EXPERIMENT_2_1_SCOPE_ROLES_20261213.md) ・ [依頼](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/c9cd52c8c1015b1d5db9be511b0622d15347628e/docs/truss_20261213/REQUEST_ASTRA_TRUSS_2_1_PRIMARY_20261213.md)
枝 astra/truss-2-1-20261213、examples/truss-2-1/。事前の解の候補・個数の入力なし。監査の下見、検算枝を閲覧していない。

| 登録 | 記録 |
|---|---|
| [文献](https://github.com/cotaxxxx/GeoEnclosure/commit/2887c845520b476566774ce3f3365780e8105426) | LITERATURE.md に検索範囲・申告 |
| [事前登録](https://github.com/cotaxxxx/GeoEnclosure/commit/b5e92018fdce8bda19d8d8c1d2ebbcf7b20b4ec5) | PLAN.md、DERIVATION.md、PLAN_INPUTS.json に見積もりと判定規則 |
| [コード](https://github.com/cotaxxxx/GeoEnclosure/commit/bed4c6d3f5828286491513fc5fbc68d40697e205) | CODE_NOTES.md、smoke_results.txt、synthetic_results.txt |
| [入口原票](https://github.com/cotaxxxx/GeoEnclosure/commit/adffea1b32ad17996ccb111696dd12a3b91e1a07) | ENTRY_STOP.md、entry_results/ の原票と停止記録 |
| [再読](https://github.com/cotaxxxx/GeoEnclosure/commit/1d89e0cbc9cab85ad547246d95d82b60d522cb7b) | REPORT.md、原版 original/、読取差分、原票に対応する result.json |
| [二版の束](https://github.com/cotaxxxx/GeoEnclosure/commit/21e5b7df534aa987be7927a07282d2d6a93d9033) | 追記前の基点 |
| [事前登録追記](https://github.com/cotaxxxx/GeoEnclosure/commit/c5b88c4ee89ba263b30c4933394debb57d86b1f1) | PLAN_ADDENDUM_THIRD_VERSION.md、PLAN_INPUTS.json |
| [三版の固定](https://github.com/cotaxxxx/GeoEnclosure/commit/dc619c069105a12312b4826ab9e48cdf04655623) | FROZEN.sha256、旧一覧と変更前のファイルを previous/ に保存 |
| 三版の試し | THIRD_VERSION_TESTS.md、smoke_domain_results.txt、synthetic_domain_results.txt |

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
python3 -B -c 'from check_saved import check_archive; check_archive()'
sh build.sh
```

FROZEN.sha256 は三版のコードと試しの前に固定した資料を確認する。previous/FROZEN.sha256 は二版の一覧、original/FROZEN.sha256 は初回測定時の一覧。旧一覧のファイルの所在は check_archive が照合する。旧版の一覧を直接現行のコードに適用しない。SHA256SUMS.txt は新しい試しの結果を含む。アーカイブ本体と外部ハッシュ、内部一覧自身、ビルド生成物を除く。

## 研究 PC のみ ｜ 別の実行承認後

Dig が監査と Judge の本番裁定を確認してから、一度に一束、各工程一度、再試行なし。上の照合・ビルド後、新規の出力先を指定する。JUDGE_EXECUTION は本番実行を認める裁定の 40 桁 commit。引数形式の検査は裁定内容を読む作業を代替しない。今回の事前登録承認で起動してはならない。

```bash
set -eu
: "${JUDGE_EXECUTION:?separate Judge execution commit required}"
python3 -B pc.py results --judge-execution "$JUDGE_EXECUTION"
```

①素朴 → ①範囲だけ → ①Geo → ②素朴 → ②範囲だけ → ②Geo。各回 solver の後に reader を直列で走らせる。出力先が既存なら起動しない。中断・異常時は残った記録を保全し停止。未決は正常な区画状態。実行後は各組の ledger.bin、索引 cells.csv、summary.json、進捗、比較 JSON、三版を並べた範囲別 SVG、RUN.json と RESULT.json を確認する。結果の比較は総判定数に加えて数えた区画の重なりと未決の内訳で行う。100 MB を超える台帳は研究 PC に残し、台帳についてはハッシュ・バイト数・判定数のみを登録する。研究目的の区間演算の診断であり、構造設計の安全評価には使用しない。
