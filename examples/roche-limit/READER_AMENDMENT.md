# 実例 2　独立検算 reader の修正報告

2026-12-09 JST。承認 `ROCHE_CHECK_READER_AMENDMENT_APPROVAL`。上限・見積もり・証明は実装前に [a315f3a](https://github.com/cotaxxxx/GeoEnclosure/commit/a315f3ad5c5e22c90cd2673ef9e458cdd1e0f26b) で固定した。DIAGNOSTIC_ONLY。

## 二つの記録

| 対象 | 登録済みの研究 PC 台帳に対する結果 |
|---|---|
| solver／登録済み | COVERED。1,335呼出し、88訪問、119行。元の登録を使用する。[73d5b75 の result.json](https://github.com/cotaxxxx/GeoEnclosure/blob/73d5b756fe31c9410c3104e3f466f809c16948ad/examples/roche-limit/results/output/result.json) |
| reader0／登録済み | UNCONFIRMED、理由は `reader did not certify RISING`。22呼出し、0.065552712 CPU秒。[旧登録の reader.json](https://github.com/cotaxxxx/GeoEnclosure/blob/73d5b756fe31c9410c3104e3f466f809c16948ad/examples/roche-limit/results/output/reader.json) |
| reader1／今回 | 実台帳は未実行。今回確認したのは人工台帳での動作。次は chat の差分監査。 |

入力を固定するため、登録された ledger.jsonl、result.json、identity.json の SHA-256 を照合する。旧 reader は c8ef556 の archive をそのまま同梱し、当時の manifest と照合した一時展開先で当時の reader.py を起動する。旧 archive の SHA-256 は `95d3f530ec8108c14dd5fc97635bec71c18a993fbeea0bae0fd1296389f8224d`。旧ペイロード内の reader.py と本束直下の reader.py は同一。今回の manifest は reader1 用で、元の solver 出力は引き続き旧 manifest に結び付く。

## 二行の clip の意図

旧 reader の二行は、h と各 field について solver と reader の区間が交わるかを検査するために書いた。V.clip は新しい区間を返す。交わらないと V の構築で例外が出る。交わる場合は戻り値を捨てるため、その後の reader の端点は変わらない。今回の二葉の未確定は、旧 reader 自身の包囲が零を含んだことによる。reader1 は元行だけで `overlaps` を明示的に検査する。各追加子では両端の形と reader 自身の R から包囲を作り直し、solver の c も数値区間も渡さない。LOW の内部基準点も reader が自分で評価する。

## 上限と見込み

元の葉から深さ4まで。追加二分は有理中点、両子の閉区間を読む。核呼出しは元行・予備評価・追加子の合計8,192回まで。条件の向きが逆、深さや呼出しの上限、片子未決は UNCONFIRMED。最大候補の凸包では、元の tag に加えて曲率が負になることも同じ覆いで確認する。各終端に厳密不等式の余裕を有理区間で記録し、元の葉には成立した子の余裕を包む区間を返す。

Judge の表を用いた紙上の目安は、行10の RISING が1段、行44の CONCAVE が4段。reader の余分な片側幅が半減すると仮定したとき、行10の下端は1段で約 +0.00105、行44の上端は4段で約 −0.0019 になる。この仮定は実測していない。両方がこの深さで、他の行を細分しない場合の上限は 6,342 呼出し。[仮定と算式](PLAN.md)

## 人工台帳で確かめたこと

- 人工の放物線で、X=[2087/8192,1103/4096] の親では傾きの符号が未決になり、左右の子がそれぞれ RISING を証明した。平衡形の中心候補を全行で差し替えても reader1 の成立判定は同じだった。
- 同じ葉の tag を FALLING に変え、親では交わる偽の負区間を solver 側に書いた。元の葉の交差検査は通り、追加子の reader 自身の傾きが正なので UNCONFIRMED になった。
- 親で曲率が零を含む人工の CONCAVE 葉は左右両子で確認できた。左だけが確認でき、右に傾きの零がある人工例は未確認のまま止まった。
- 元行の h や field の空交差、欠落行、存在しない tag、厳密余裕ゼロを拒否した。深さ4、8,192呼出しの打切りも検査した。人工台帳では旧 reader の CLI が元の manifest と入力の同一性を確認して VERIFIED を出すことも確かめた。

この作業では検算側の実台帳を入力した実行はゼロ。修正版について、最大の一意性や保証区間の独立確認は次の監査と研究 PC の記録に残る。[人工の検査記録](SYNTHETIC_READER_TESTS.txt) ／ [二つの reader の手順](RUN_PC.md)
