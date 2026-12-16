# 使用した公開 API

基準は [API.md](../../package/API.md) と [LEDGER_FORMAT.md](../../package/LEDGER_FORMAT.md)。
GeoEnclosure 0.3.2 の公開モジュールだけを import した。python-flint の直接 import はない。

| 公開名 | この束での用法 |
|---|---|
| box.Box、Box.bounds、Box.midpoint()、Box.split() | 全域、整数格子の照合、平均値形式の中心、K,L の二分 |
| enclose.precision、from_box、point、interval | 明示した backend、128ビット精度、正確な入力からの包み |
| enclose.Interval.bounds()、四則、単項負号、abs | 区間の演算、格子へ外向きに丸めるための正確な端点 |
| enclose.sq、sqrtp、atan、sin、cos | 振幅、π=4 atan(1)、蹴り、導関数、対角線と継ぎ目 |
| enclose.clip、hull | 包みの共通部分、対称な誤差の包み。空の共通部分なら停止 |
| ledger.Problem、Conventions、Header、header_bytes | 固定式、領域、主張、境と予算、見出しの完全一致 |
| cover.run、SPLIT、DECIDED、UNDECIDED | 外側の二分、葉、台帳と要約 |
| check.verify、CheckReport.tiling・summary・replay | 全葉の構造、集計と固定式の再評価 |

ネイティブ観測式は axis, q, add, sub, mul, div, sq, sqrtp, atan, sin, cos。
返された有理端点は分子と分母を整数として読む。二進浮動小数点を根の採否に使わない。
可変個数の角度帯、成立する根での向きの判定、整数の枝の照合、角度台帳と CSV はこの例が担当する。
