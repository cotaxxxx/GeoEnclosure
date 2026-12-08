# ラグランジュ点・正の束：研究 PC 結果（2026-12-08）

**DIAGNOSTIC_ONLY。数学的な採否は chat の監査後、Judge が判断する。**

実行状態：`PARTIAL`。原本登録の照合状態：`PASS`。
この二つは別の状態である。計算が BUDGET／UNRESOLVED／PARTIAL になったこと自体を、ファイル同一性の不一致へ読み替えない。

## 固定した対象

- 正の束：`803a235412cf129f972c2913f4c5abed9ec149a6`（GeoEnclosure、`examples/lagrange-points/`）。
- Judge 実行承認：`73875f005b8692936571c454658dee456b4ae332`。
- 登録先の枝：`dig/lagrange-points-primary-result-20261208`。
- 使用した計算核 SHA-256：`9a68c3bd40d000bf0996f5d8a0a51b7beef63eeb7d6a167b2c0f5f1e25183960`。
- 固定した束と承認文書の19ファイルは、取得時の SHA-256・Git blob・バイト数と照合し、`provenance/` に保存した。

## 実行と停止条件

- 開始（日本時間）：2026-12-08T19:01:57.212664+09:00
- 終了（日本時間）：2026-12-08T19:13:57.438840+09:00
- 操作全体の壁時計秒：720.2260672110006
- 主実行は一回。既定の naive → ge の順序、入力、分割、回数予算は変更していない。
- 主実行の壁時計10800秒、または RSS 8,000,000,000 bytes超で、親監視から SIGINT を一回だけ送り、最終化を待つ。
- 素朴版の BUDGET は予定された結果として記録し、予算を延ばさない。
- 主実行の PARTIAL／INCONSISTENT／非0終了では、そのまま保全して報告する停止指示に沿い、追加の verify を起動しない運用とした。README に省略の条件が明記されているという意味ではない。
- `OPERATOR_RESULT.json` の実行状態は変更していない。開始ラッチのPID、各段階のPIDの消滅と末尾の `OPERATOR_FINISHED` を確認してからコピーした。

| 段階 | 終了コード | 壁時計秒 | 子CPU秒 |
|---|---:|---:|---:|
| BUILD | 0 | 0.5005466600000545 | 0.250173 |
| SMOKE | 0 | 10.00187336199997 | 9.611044000000001 |
| MAIN | 0 | 472.68504386099994 | 472.13243900000003 |
| RESULT_HASH | 0 | 1.500741416999972 | 1.2752609999999869 |
| VERIFY | 1 | 235.5358003309998 | 235.43744600000002 |

停止理由（操作記録の原文）：Stop: VERIFY exited 1

## smoke の承認読み替え

`smoke checks: all ok` と、HIGH・LOW × naive・ge の4行について、status、tests、tube segments、leaves、excluded、open boxes、open tube intervals、max depth の一致を進行条件とした。CPU秒は比較から除外した。
gzip に依存する2つの digest は保存するが、登録値との一致は進行条件にしない。smoke に元から含まれる人工入力の再現性・中断・改変検出試験は、主実行の再実行ではない。

- smoke 比較状態：`MATCH`。
- digest 比較の記録：`{"HIGH": true, "LOW": true}`。
- 全4行と実際の出力は `SMOKE_COMPARISON.json`、`SMOKE_RUN.log` を参照。

## 各版の記録

| 版 | status | 完了した帯 | 予定の帯 |
|---|---|---:|---:|
| naive | BUDGET | 13 | 13 |
| ge | COVERED | 13 | 13 |

`RESULT.json` に全体の status はない。最上位の `state=DIAGNOSTIC_ONLY` と、各版の状態を区別する。主実行の exit 0 だけを COVERED と読み替えない。

## 束内の独立検査

- `INDEPENDENT_CHECK.json` の最上位 `agreement`：`False`。
- 束内の別コードによる読み直しであり、chat の監査や③の独立束と同一視しない。登録処理では、この検査も計算核も追加起動していない。
- verify が追加した `INDEPENDENT_CHECK.json` が存在する場合は完全原本archiveに含め、64MiB未満の場合だけ閲覧用にも併記した。主実行が作った `output/RESULT_SHA256SUMS.txt` は変更していない。
- `agreement=False` や読み直しの INCONSISTENT は検査の原記録として保存する。ファイルのコピー・ハッシュ照合の失敗とは別に記録する。

## 保存した原本と登録確認

- 主実行の完全な出力は `output-originals.tar.gz`（またはその固定64MiB parts）に、先頭ディレクトリ `output/` を保って保存した。空ファイル・未完の台帳も含む。
- 閲覧用の `output/` には64MiB未満の原本だけを併記し、64MiB以上の単一原本は置かない。`build/` はビルドディレクトリ全体をコピーした。
- 全archiveメンバーを展開せずストリームで読み、各メンバーのパス・バイト数・SHA-256が元原本と一致することを照合した。分割時は登録partsを順に読み直し、連結全体のSHA-256も照合した。
- `ARCHIVE_MEMBERS.json` は全原本のパス・サイズ・SHA-256、`ARCHIVE_STORAGE.json` はarchive全体と各登録ファイルのサイズ・SHA-256を記録する。元の完全archiveは研究PCの作業先に保持する。
- 操作・準備記録、smoke出力、主実行とverifyの標準出力／標準エラー、時刻・終了コードを保存した。未生成のファイルは新しい計算や代用ファイルで補っていない。
- `provenance/operator_once.py` は研究PCで実際に使った運用ラッパー。`provenance/package_result.py` はこの登録処理のソース。
- `RAW_COPY_INVENTORY.json` は取得元・保存先・バイト数・SHA-256 と未生成の記録。`POSTRUN_IDENTITY_CHECKS.json` は同一性・JSONメタデータの照合記録。
- 登録時の子コマンドは既存マニフェストに対する `sha256sum -c` だけ。数学計算、verify、smoke、ビルド、Git操作は起動していない。
- 登録ルートの `RESULT_SHA256SUMS.txt` は自身を除く全登録ファイルを列挙する。

### 未生成と不一致

- 未生成の記録数：0。
- 登録確認の失敗数（不一致・読取りエラー・必須ファイルの欠落）：0。

## 完全原本の復元

- 原本ファイル数：36。
- 原本合計バイト数：722321241。
- 完全archiveのバイト数：129824660。
- 完全archive SHA-256：`15b347233964332d70806541fe71ad233c5f2f9b83ce28a16e1c5bc316cf0941`。
- 登録形式：`fixed_size_parts`。

次を登録ディレクトリで順に実行する。まず登録ファイル、次にarchive全体、最後に復元した原本の一覧を照合する。復元はファイル操作だけで、科学計算やverifyは起動しない。

```bash
set -e
sha256sum -c RESULT_SHA256SUMS.txt
cat output-originals.tar.gz.part[0-9][0-9][0-9][0-9] > output-originals.tar.gz
printf '%s  %s\n' '15b347233964332d70806541fe71ad233c5f2f9b83ce28a16e1c5bc316cf0941' 'output-originals.tar.gz' | sha256sum -c -
tar -xzf output-originals.tar.gz
(cd output && sha256sum -c RESULT_SHA256SUMS.txt)
```

復元時に `output/` へ併記した小原本を同じ内容で展開する。元マニフェストの作成後に追加された `INDEPENDENT_CHECK.json` がある場合もarchive内に保持し、そのハッシュは `ARCHIVE_MEMBERS.json` と外側の一覧で追跡できる。

この確認のために、主実行・smoke・verifyを再起動する必要はない。
