# 4-3　使用した公開 API

根拠は [API.md](../../package/API.md) および [LEDGER_FORMAT.md](../../package/LEDGER_FORMAT.md)。
計算時の依存は GeoEnclosure 0.3.2 とその指定する Arb 環境。内部モジュールを参照しない。

| 用途 | 使ったもの |
|---|---|
| 版と入力範囲 | `geoenclosure.__version__`、`box.Box`、`Box.bounds`、`Box.backend` |
| 見出しの固定 | `ledger.Problem`、`ledger.Conventions`、`ledger.Header`、`ledger.header_bytes` |
| 問題の設定 | `Header.problem`、`Problem.name`、`Problem.probes`、`Header.domain`、`Header.budget`、`Header.backend` |
| 角の抽出と観測式 | `enclose.from_box`、`point`、`clip`、`sq`、`sqrtp`、`exp`、`sin`、`cos`、`atan`、`Interval.bounds`、区間の加減乗算・単項マイナス・絶対値 |
| 符号 | `read.sign` と `read.Sign` の POS、NEG、EXACT_ZERO、CONTAINS_ZERO |
| 分割と台帳 | `cover.run`、`SPLIT`、`UNDECIDED`、`DECIDED`、`NO_SOLUTION` |
| 集計 | `ledger.Summary` の calls、total、excluded、`Totals` の leaves と volume |
| 検算 | `check.verify`、`CheckReport` の summary、tiling、replay、`box.Tiling.leaves` |
| 試験で追加 | `box.Box.split`、`enclose.precision`、`enclose.interval`、区間の除算 |

評価用の構文木は登録した問題から取得する。観測端点は検算済み台帳の分数文字列と
照合する。背面間の共通部分の確認は計算後に標準の Fraction で正確に比較する。
