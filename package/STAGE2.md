# 段 2　実装と自己試験の記録

2026-12-13　Astra　`GE_PACKAGE_V0_1_DESIGN_APPROVAL`　**DIAGNOSTIC_ONLY**

正本は [GeoEnclosure 6c650c6](https://github.com/cotaxxxx/GeoEnclosure/tree/6c650c6e595e4ff9d3312ade595e7ad9abc7626c/package)。二つの仕様書は改変していない。

| 仕様 | SHA-256 |
|---|---|
| LEDGER_FORMAT.md | `5e9178feed618335e26bcf72e4e03f50664ec06b2be9459543381111ae8fdfeb` |
| API.md | `e7ddb58cb31714f3bae1b05e118ff8aec0fe8e801befb1b19cb73782d83f89a1` |

## 計算前の登録

各ファイルは頭書き一行。ハッシュは末尾 LF を含む。一次式は [5acbd9a](https://github.com/cotaxxxx/GeoEnclosure/commit/5acbd9a717698e8b54673fc27cdfecebb9f02eb2)（17:41:49 JST）、演算の試験は [9683c82](https://github.com/cotaxxxx/GeoEnclosure/commit/9683c8285399b3e7e18df40fc55af920dc431d6d)（17:47:50 JST）で登録した。

| 頭書き | SHA-256 |
|---|---|
| [一次式 Arb](prereg/selftest_arb.jsonl) | `a89a9fc3d47783855c775569a8207e611ba106a3b7e663c3486f8738e676df2f` |
| [一次式 stdlib](prereg/selftest_stdlib.jsonl) | `f746777f2323aa20b89429f567b0588fbb2058074a6b72dd62e2b6191ba5dd94` |
| [演算 Arb](prereg/probes_arb.jsonl) | `cba944e7679bbc5e8aca29751a00acf9ef8124cca0dccd4d883679cf5b2a801d` |
| [演算 stdlib](prereg/probes_stdlib.jsonl) | `14516506fe2ad25c880f452f8f2e11793ef2e60299d83694c4ce210978fec332` |

公開 API に、登録用の一行を返す補助関数 `ledger.header_bytes(header)` を加えた。計算側が履歴を管理できるよう、[README](README.md) に登録と照合の手順を示した。合格の題の頭書きは各題の定義が決まった後、計算前に別途登録する。

## 結果

Linux x86_64、python-flint 0.9.0、FLINT 3.6.0。Arb は CPython 3.10 以上向け abi3 の同一 wheel を使った。stdlib は flint のない探索パスで試した。各欄は独立に 30 試験を実行した結果。[全出力](evidence/stage2/selftest.txt) に各試験名を収録した。

| CPython | ソース Arb | ソース stdlib | zip Arb | zip stdlib | zip 自動選択、flint なし |
|---|---|---|---|---|---|
| 3.10.22 | FAILURES 0 | FAILURES 0 | FAILURES 0 | FAILURES 0 | stdlib、FAILURES 0 |
| 3.11.18 | FAILURES 0 | FAILURES 0 | FAILURES 0 | FAILURES 0 | stdlib、FAILURES 0 |
| 3.13.5 | FAILURES 0 | FAILURES 0 | FAILURES 0 | FAILURES 0 | stdlib、FAILURES 0 |

- `python -B -S -m geoenclosure.selftest --backend arb` と `--backend stdlib` を実行。Arb は PYTHONPATH に python-flint の展開先を加えた。zip の試験ではソースの外から zip を PYTHONPATH に置いた。自動選択は土台の指定を省略。
- 1 変数の一意根・解なし、接触や特異行列の未決、符号、事前宣言、末尾の二分、欠落・重複、状態と端点、異なる版・土台などを確認。高精度から低精度に移った後の符号反転と絶対値の再丸めを防ぎ、回帰試験に加えた。
- 重複キー（エスケープを含む）、`-0`、指数表記、非有限数、単独サロゲートを個別に試し、台帳の改変後に要約内の SHA-256 も更新した上で、各入力を該当する読み取りエラーで拒否した。
- 追加確認として、Arb のない環境で Arb 台帳の構造と集計を照合でき、指定葉の再評価は停止することを確認。ローカルで外部索引を使わず、必須依存なしと追加依存 `[arb]` の両方のインストールも試した。

### 正本 §8 の照合

両土台で台帳と要約がそれぞれ §8 とバイト単位で一致。判定 6/6 回。4 葉のうち第 0〜2 葉で区間一致、第 3 葉は未訪問。構造の一致と個別の観測式の再現だけを確認した。

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 2 | 1/2 | 3/4 | 3/4 |
| 除外 excluded | 1 | 1/4 | 1/8 | 1/8 |
| 未決 undecided | 1 | 1/4 | 1/8 | 1/8 |
| 全体 total | 4 | 1 | 1 | 1 |

未決 1 葉の理由は `BUDGET`。主張には解なしの 1 葉を含む。

| 対象 | SHA-256 |
|---|---|
| Arb 台帳 | `15dbf4e79d18ab7188799d258e6d4a3eb10ba6e5adf6b4d20ecf4d0d6c5140e5` |
| stdlib 台帳 | `8f22229c256e72475b633cbb6113fac52807f2ba7dab40526b7eb8a13dca1461` |
| 自己試験の全出力 | `77ea07d3edbd1c28a4fbd8764c6b1ef5431e4c6e7c9b8d65b5a5665a4b40a0db` |

## 配布用の束

`package/` で `python -B build_backend.py` を実行すると同じ zip と wheel を再生成できる。CPython 3.11 と 3.13 で両ファイルのハッシュの一致を確認した。zip は部品、自己試験、仕様、使い方、試験用頭書き、ビルド手順と人工問題の計時を含む。ビルドの依存も標準ライブラリだけである。

| ファイル | SHA-256 |
|---|---|
| geoenclosure-0.1.0.zip | `af3485ca0bcc771ee7244ca90074de805c431e0aee8b4b517ea51be43084352c` |
| geoenclosure-0.1.0-py3-none-any.whl | `28f3a9c6a92aec45b64b615cb2fc21ab8063bf51409c7dac97b98cbfbff2e4e9` |

[2-1 の初期見積もり](ESTIMATE_STAGE2.md) は仮定を含む。合格の題の作成、煙の検査、研究 PC での本番はこの記録の範囲外。
