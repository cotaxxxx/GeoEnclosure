# 4-2 で使用した GeoEnclosure 0.3.2 の公開 API

基準は [API.md](../../package/API.md) と
[LEDGER_FORMAT.md](../../package/LEDGER_FORMAT.md)。入力の有理数は組み込み整数または
既約分数の文字列。区間用の四則演算と二乗は選択中の背面で実行する。

| 用途 | 公開関数・型・属性 |
|---|---|
| 版の確認 | `geoenclosure.__version__` |
| 区画と二分 | `box.Box`、`Box.bounds`、`Box.backend`、`Box.split` |
| 事前登録 | `ledger.Problem`、`ledger.Conventions`、`ledger.Header`、`ledger.header_bytes` |
| 登録した観測式と設定 | `Header.problem`、`Problem.name`、`Problem.probes`、`Header.domain`、`Header.backend`、`Header.budget` |
| 包み | `enclose.from_box`、`enclose.point`、`enclose.sq`、`Interval` の加減乗算と `bounds()` |
| 符号 | `read.sign`、`read.Sign` の POS、NEG、EXACT_ZERO、CONTAINS_ZERO |
| 外側の探索と台帳 | `cover.run`、`cover.SPLIT`、`cover.DECIDED`、`cover.UNDECIDED` |
| 集計 | `ledger.Summary` の calls、total、excluded、`ledger.Totals` の leaves、volume |
| 検算 | `check.verify`、`CheckReport` の summary、tiling、replay、`box.Tiling.leaves` |
| 単体試験で追加 | `enclose.precision`、`enclose.interval` |

分類器は登録済みの構文木から axis、q、sq、add、sub、mul の6種だけを扱う。
外部の台帳から命令を受け取らない。区間演算は上表の関数に委ねる。
台帳の JSON 行は検算に成功した後、公開された形式に沿って読み、区画・判定・端点を照合する。
