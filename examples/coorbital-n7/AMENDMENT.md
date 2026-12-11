# N=7 正の束 v2：正七角形の入口半径の改訂

日付：2026-12-11 JST（裁定の日付）。証拠の格：DIAGNOSTIC_ONLY。
対象枝：astra/coorbital-n7-20261211。
v1 の最終commit：2ff401e1ef73da09b044cef3a9116f7ec95d799c。
裁定・修正依頼：experimental-mathematics-ai-collaboration @ 12a36b88ce6186d5441ce97ca7d305139535452b。

- [裁定・監査](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/12a36b88ce6186d5441ce97ca7d305139535452b/docs/coorbital_n7_20261211/CHAT_AUDIT_ASTRA_COORBITAL_N7_ENTRY_STOP_2ff401e.md)
- [修正依頼](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/12a36b88ce6186d5441ce97ca7d305139535452b/docs/coorbital_n7_20261211/REQUEST_ASTRA_COORBITAL_N7_ENTRY_AMENDMENT_20261211.md)

## 何を見て変えるか

v1の入口原票では、正七角形の固定半径2^-16周のA地図で、縮小率上界2.3329887396346365となりKrawczykの厳密内包も成立せず、入口全体がSTOPした。Oは0.6871058788838944で内包した。別の事前登録済み候補半径列では、Aの半径2^-18周の上界0.5832268917928047と厳密内包が得られている。

指定された監査文書の独立再計算は、Aで約2.3328（2^-16）・0.5832（2^-18）、Oで約0.6870（2^-16）・0.1718（2^-18）を報告し、STOPはコードの誤りではないと判定した。監査の値は浮動小数点に余白を付けた診断であり、この束の区間証明書とは区別する。監査文書の記載を読んだが、chat_checks/のコード・出力ファイルや検算枝は読んでいない。

Judgeが両版共通の2^-18周への変更と、v2入口の一度だけの再測定を承認したため、以下の限定変更を事前に固定する。

## 変更内容

| ファイル | 変更 |
|---|---|
| PLAN.md | 入口条件3の固定半径のみ、A・O両方で2^-16周から2^-18周へ |
| PLAN_INPUTS.json | entry_regular_radius_bits: 18 を追加して専用入口半径を明示 |
| entry.py | 正七角形専用箱の半径を上記固定入力から読む。両地図に同じ値を使う |

正七角形の固定有理座標k/7、対の奇性による紙の恒等式との整合、箱全体の許容域内包含、Krawczyk厳密内包と縮小条件はすべて保持する。

入口条件1・2・4、候補半径列、CPU上限12秒・全体wall上限180秒、524288判定の本番上限、reader上限、格子、精度、二分の規則、4工程の分け方と起動手順は変更しない。その他の実行コード・導出も変更しない。

## 保存と測定順序

1. このAMENDMENTを、v2のコード変更・入口測定より前に別commitで登録する。
2. v1の全ファイルを development/v1_entry_stop/ にバイト同一で保存する。コード、PLAN、固定入力、FROZEN、入口STOP原票、報告、人工試験、配布束とハッシュを含む。
3. v1配布束のSHA-256は 917b26131b2147b8139719f46de56a108f11ab0fc9cbc4b3c3b1493b53217c7a。元のcommitも保持する。
4. v2の限定変更と更新FROZEN・SHA256SUMSを別のコードcommitで固定する。入口記録の有無・版が混ざらないよう、旧入口記録と旧配布物は保存先に置き、v2入口出力先は新規に作らせる。
5. v2入口を作業機で一度だけ測る。保存原票からの合否再構成は可。18条件を結果どおり報告し、その後に入口原票・報告・v2配布束をcommitする。
6. synthetic_results/results.jsonのFAILを含む人工試験記録はバイト同一で継承する。人工試験は流し直さない。

manifestは変更ファイルと保存記録を反映して更新する。配布tarとそのハッシュは自己参照を避けて当該版のmanifest外に置く。記録文書・配布物の更新は、この限定変更を説明・固定するためのものに限る。

## 本番の扱い

PASSでも研究PCでの本番はここでは開始しない。監査と別のJudge実行承認を要する。裁定が定めた研究PCの順番（Museの検算の束を先に実行）と、一度に一つの束の規則を保持する。
