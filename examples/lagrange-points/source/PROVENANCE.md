# 承認・独立性・参照範囲

2026-12-08 JST · INDEPENDENT_CHECK · DIAGNOSTIC_ONLY

この束は Judge の追加裁定に基づく ChatGPT 側の独立検算である。公開用の正の束を置き換えない。他の作り手のラグランジュ点の束・導出・実装・診断・結果を参照していない。登録先は `cotaxxxx/GeoEnclosure` の `chatgpt/lagrange-points-20261208`、`examples/lagrange-points/` だけである。

## 固定した裁定原本

- 当初の依頼：experimental-mathematics-ai-collaboration `37bf81c058b442571734e2e18b9dad3d28455fec`、`docs/JUDGE_RULING_LAGRANGE_EXAMPLE_RESUME_20261208.md`。写しは `SCOPE_ORIGINAL_37bf81c.md`。
- 追加裁定を含む現在の原本：同リポジトリ `64f3d33c4c57e376240a8acbe1e1c4e8004b4200`、同じパス。写しは `SCOPE.md`。Git blob `c042c41f4ea75b86a6713bf7336289ec75d4cf42`。
- ユーザーの追加指示で登録枝名を上記に確定し、以後 GeoEnclosure のほかの枝を参照していない。

## 追加裁定前に読んだ形式の参考

当初の依頼で指定された `examples/README.md` と検算例0の計画・README・入力・MANIFEST・ビルド手順を、三点セットと登録順序の参考として読んだ。検算例0の数値結果や計算コードを、このラグランジュ点の導出・評価に用いていない。

- `examples/README.md` の参照 blob：`d197079661abcc2083246f1e520649a2c9da8511`。
- 当初指定の検算例0の固定参照：`53319d86cefbd6e9ef7c635db47790750f5777c2`。追加裁定後はこの枝を再参照していない。
- 指定枝を作成した際の基点は、追加裁定前に確認済みの `90c2856d7aa64441b0475fe26f6bc93fc7277fd2`。書き込みは指定枝に限定した。

## 今回の実装と確認

形の境界・予算・分割・根のガイドは解析と固定規則から決めた。実問題の値を診断する計算は行っていない。人工の有理数、人工の一次・多項式写像、人工の台帳でだけ確認する。5点の実際の区間、被覆状態、素朴版と Geo 版の所要時間は本登録時点で未取得である。

`verify_certificate.py` は計算側のモジュールを import せず、別に書いた正確な有理数演算と192ビット絶対格子の平方根で読み直す。この自己検査は、今後の chat による差分監査や他の作り手との照合を代替しない。
