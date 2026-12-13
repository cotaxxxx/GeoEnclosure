# 実験数学 2-1 再戦 ｜ 入口報告

2026-12-13 JST　Astra　TRUSS_2_1_V2_PREREG_APPROVAL　DIAGNOSTIC_ONLY

**入口 PASS。測定一回、初回の読取りも正常終了。** 初戦の入口と独立の出力先。初戦の原票を流用していない。

[初戦からの変更の事前登録](https://github.com/cotaxxxx/GeoEnclosure/commit/8752558f4b0ad1d69345027016561f900d95879a) → [コード](https://github.com/cotaxxxx/GeoEnclosure/commit/398cbc9da26bdcd648fca447eaa89e3902c531e3) → [煙検査の停止記録と評価順の修正](https://github.com/cotaxxxx/GeoEnclosure/commit/6554f4e1c2ee194b5497c7bdcf7741ce0b24940e) → [人工検査](https://github.com/cotaxxxx/GeoEnclosure/commit/cb085e939f6a10ad9b045a4f0e9a4160d90c109c)。直前の 29 ファイルの Git オブジェクトを照合し FROZEN.sha256 の一致を確認した。

| 項目 | 記録 |
|---|---|
| FROZEN.sha256 の SHA-256 | 2caf195d05bc36fb050d374075d88a161e52c4800c4eb1b0e84d699b0e13f4a9 |
| 測定した build/primary の SHA-256 | 4c5fde07e4cf3a80fe71df6ddc2629be74687e1f17b87826ace4918cbef5a7b4 |
| 原票 entry_results/enclosures.json の SHA-256 | 3c801c2a2e005d814843216c66d9601dc48fe1c864c67eeff4f140219fdf5671 |
| entry_results/result.json の SHA-256 | e65808094cc60e83e8180f867e6e3a60c7b9b2b84b719e6af300cec957f1c9dc |
| 実行環境 | Linux x86_64、g++ 14.2.0、Python 3.12.16 |

無荷重で p=(0,1/5) は二本とも自然長。共通の直交座標の証明書を一回だけ作成した。両棒が物理範囲内で、半径 1/16384 の B に対し K⊂int B。K の x 成分は ±6.535×10⁻⁹ 以内、y 成分は [0.19999974638,0.20000025362] 以内。正確な端点は原票に記録した。縮小率上端は約 0.00415519529、規定の 3/2 倍拡大 10 段後の U で約 0.239965438。U の区間行列式も 0 を除いた。

計画固定の 4 点で、独立に計算した 90 桁の Decimal の二成分を素朴式、Geo 式、共通式の区間が全て含んだ。合計 12/12 組、24 成分。範囲だけの版は素朴式と同じ関数を使用する。入口は局所の整合検査である。区画の抜き取り試走および研究 PC の本番は行っていない。未決の減少や優劣は未判定。
