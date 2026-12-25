# GeoEnclosure

**Decide What to Measure. Enclose Values. Read Signs.**  
**何を測るか決める。値を包む。符号を読む。**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24421364.svg)](https://doi.org/10.5281/zenodo.24421364) [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25378300.svg)](https://doi.org/10.5281/zenodo.25378300) [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25619928.svg)](https://doi.org/10.5281/zenodo.25619928)

**Zenodo：** 研究ノート v1.0（日本語が正本、英訳）、基準 v1.1、GeoEncloseReader 0.6.0 を一つの登録として公開（2026-11-22）。DOI [10.5281/zenodo.24421364](https://doi.org/10.5281/zenodo.24421364)。引用はこの DOI でお願いします。

**GeoEnclosure 1.0（2026-12-18）：** 研究ノート、実例 5 題、実験数学 5 系列 13 本、研究 2 本をまとめた総覧（英語が正本、日本語版を添付）と、GeoEnclosure software 1.0（ソフト部品、版番号 0.3.2、タグ `software-1.0`）を一つの登録として公開。DOI [10.5281/zenodo.25378300](https://doi.org/10.5281/zenodo.25378300)。ソフト 1.0 を使ったときは、この DOI で引用をお願いします。

**GeoEnclosure software 1.1（2026-12-25）：** ソフト部品（版番号 1.1.0）を、手引き、AI 向けプロンプト集、仕様書（英語と日本語）とともに、単独の登録として公開。DOI [10.5281/zenodo.25619928](https://doi.org/10.5281/zenodo.25619928)。zip は commit `7a3a38c` の `package/` から作ったもの。ソフト 1.1 を使ったときは、この DOI で引用をお願いします。

> Furuta, K. (2026). *GeoEnclosure software 1.1: A Python Package for Interval Enclosure, Sign Reading and Verifiable Ledgers* (Version 1.1) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25619928

> Furuta, K. (2026). *GeoEnclosure 1.0 Compendium: Decide What to Measure, Enclose the Values, Read the Signs — A Research Note, Five Worked Examples, Five Series of Experiments, Two Research Papers and a Software Package* (Version 1.0). Zenodo. https://doi.org/10.5281/zenodo.25378300

> Furuta, K. (2026). *GeoEnclosure: A Methodology of Interval Enclosure and Sign Determination Based on Problem Structure* (Version 1.0). Zenodo. https://doi.org/10.5281/zenodo.24421364

GeoEnclosure は、問題の**構造**を先に調べ、適切な数式の表示を選び、**保証付き区間包囲**と**符号判定**によって不要な探索領域を除外する研究方法論の名称です。

> **基本方針：計算を増やす前に、計算を減らす方法を考える。**

## 目的

- 対称性、角度、方向、単調性などから、調べるべき量・領域を選ぶ。
- 区間演算によって関数や導関数の値を保証付きで包囲する。
- 正・負・厳密な零・零を含む未判定の状態を区別する。
- 必要な場合のみ領域を細分化し、別の表示や解析的不等式を検討する。
- 結果の**数学的主張**と**計算・監査の到達状態**を別々に記録する。

## 基本操作

| 操作 | 意味 |
| --- | --- |
| **Measure** | 結論に必要な量を決める。対称性・共通項・有効な方向から、どの量の符号が分かれば何が言えるかを選ぶ |
| **Enclose** | 値域を誤差込みの保証付き区間に包む |
| **Read** | 区間の符号から除外・保留・次の検証を判断する |

角度は重要な動機ですが、**すべての適用で角度そのものを計算する必要があるわけではありません**。

例えば `F(x)=x-x+1`, `x∈[-1,1]` は、式をそのまま区間評価すると `[-1,3]` ですが、代数的に整理すれば厳密に `F(x)=1` です。これは、細分化の前に表示を工夫する意味を示す基本例です。

## 数学的な位置づけ

GeoEnclosure は区間演算、適応的細分化、平均値形式、区間 Newton 法などを新しく発明したと主張するものではありません。**既存の精度保証付き数値計算、解析、対称性の利用、領域被覆、独立照合を問題に合わせて設計・組み合わせる方法論**として整理しています。

実際の厳密性は、各問題の定義、包囲演算の丸め保証、積分・級数の誤差界、被覆、境界の扱い、検証記録によって決まります。SHA-256 の一致だけで数学的な正しさは証明されません。

## 収録物

| 場所 | 内容 | 状態 |
|---|---|---|
| [`note/`](note/) | **研究ノート v1.0（日本語が正本、英訳を添付）**：方法の定義、三つの操作、四つの原則、初等的な例、回転楕円体の 186 箱での比較、限界、主張と根拠の対応表。§6 の数を出し直す検査スクリプト 2 本 | 著者確認済み（2026-11-21、G01〜G18）。査読前 |
| [`standard/`](standard/) | GeoEnclosure 基準 v1.1（日本語が正本）、英訳、やさしい解説、採用の判定書、v1.0 | 2026-11-20 採用。原本とバイト単位で同じ（[`PROVENANCE.md`](standard/PROVENANCE.md)） |
| [`reader/`](reader/) | GeoEncloseReader 0.6.0（監査の道具）。区間の核、自己試験、参照の数値実装 | 研究用ソフトウェア。出力は DIAGNOSTIC_ONLY |
| [`reader/GER2/examples/`](reader/GER2/examples/) | **学生向けの例題集**。標準ライブラリだけで動く | 自己試験 `FAILURES 0`（Python 3.11、3.13） |
| [`package/`](package/) | **GeoEnclosure software 1.1**（ソフト部品、版番号 1.1.0）：区間と箱、値の包み、符号の読み、Krawczyk、被覆、台帳、読み直しに、一変数の根の窓、区間係数の多項式、対称行列の正定値、式の書き方を足したもの。Python 3.10 以上、標準ライブラリだけ、または Arb。[README](package/README.md)（警告 15 項・注意 7 項）、[API](package/API.md)、[台帳の形式](package/LEDGER_FORMAT.md)、[変更履歴](package/CHANGELOG.md) | 研究用ソフトウェア。出力は DIAGNOSTIC_ONLY。自己試験 117 件。Zenodo に単独で登録（[10.5281/zenodo.25619928](https://doi.org/10.5281/zenodo.25619928)、`geoenclosure-1.1.0.zip` の SHA-256 `4b1ec6ec4b6f0e17c2cb8d2c98cd269db95dffab13b6ebd73be536fb7db6d82b`）。前の版 1.0（0.3.2）はタグ `software-1.0` と、GeoEnclosure 1.0 の総覧の登録にある |
| [`origin/`](origin/) | **着想の原本**：コラム A025「閉じた夜」（DAYBREAK、2026-11-19）。方法が生まれた経緯 | 公開版の本文の写し（原本：[note](https://note.com/open_cobra5758/n/n1208d294e040)） |

### まず動かす（例題）

```bash
cd reader/GER2/examples
python ex1_gradient_difference.py   # 勾配の差：箱を使わずに停留点がないことを示す
python ex2_three_enclosures.py      # 三つの包みと、目標による違い
python ex3_root_by_bisection.py     # 根の存在・一意性・位置を分けて示す
python selftest_examples.py         # FAILURES 0
```

### 自分の問題で試す（GeoEnclosure software 1.1）

**コードを書ける人.** ZIP を展開し、`python -m geoenclosure.selftest --backend stdlib` で自己試験（117 件）を通してから、同梱の README（警告 15 項と注意 7 項）と API.md を読んで、自分の台本を書く。動かすのに AI は要らない。

**AI と一緒に（コードを書かない人も）.**


1. AI に GeoEnclosure software 1.1 の ZIP（`geoenclosure-1.1.0.zip`）を添付する。添付できない AI には、同梱の README と API.md を貼る。
2. 調べたいこと（どの式を、どの範囲で）を伝える。
3. 何を測るかを AI と相談して決め、計算の前に台本と頭書きを書いてもらって固定する。
4. 自分のパソコンで動かす（Python 3.10 以上。動かすのに AI は要らない）。他人が書いた台本は先に読み、隔離して動かす。
5. 主張・除外・未決をそろえて読む。未決を「根がない」と読まない。できれば別の AI に、部品も台本も見せずに検算の束を書かせて突き合わせる。

手元の ZIP は SHA-256 `4b1ec6ec4b6f0e17c2cb8d2c98cd269db95dffab13b6ebd73be536fb7db6d82b` と照らす。

### Try your own problem (GeoEnclosure software 1.1)

**If you write code.** Extract the ZIP, pass the self-test (`python -m geoenclosure.selftest --backend stdlib`, 117 tests), read the bundled README (15 warnings and 7 cautions) and API.md, and write your own script. No AI is needed.

**With an AI (also if you do not write code).**


1. Give an AI the ZIP of GeoEnclosure software 1.1 (`geoenclosure-1.1.0.zip`); if it cannot take attachments, paste the bundled README and API.md.
2. Tell it what you want to examine (which equation, over which range).
3. Decide with it what to measure, and have it write the script and header before any computation, then fix them.
4. Run it on your own computer (Python 3.10 or later; no AI is needed to run it). Read scripts written by others first and run them only in isolation.
5. Read claimed, excluded and undecided together, and never read undecided as "no root". If you can, have a second AI write a check bundle without seeing the package or the script, and compare.

Check your copy of the ZIP against SHA-256 `4b1ec6ec4b6f0e17c2cb8d2c98cd269db95dffab13b6ebd73be536fb7db6d82b`.

### ライセンス

- **文書**（`standard/`、`note/`、`origin/` の Markdown と、`package/` の README・API・LEDGER_FORMAT・CHANGELOG）：CC BY 4.0（[`LICENSE-docs`](LICENSE-docs)）
- **コード**（`reader/`、`note/*.py`、`package/`）：MIT（[`LICENSE`](LICENSE)）
- 安全の方針は [`SECURITY.md`](SECURITY.md)、引用の書き方は [`CITATION.cff`](CITATION.cff)。
- Zenodo の登録と同じ（著者の判断、2026-11-22）。`origin/` のコラムは公開版の写しで、原本は note にある。

## 関連研究

- [回転楕円体族の研究](https://github.com/cotaxxxx/bg-spheroid-family)
- [三軸楕円体族の研究](https://github.com/cotaxxxx/bg-triaxial-family)
- 基準の原本の保管場所：`cotaxxxx/bg-triaxial-family` の `evidence/chat-originals/2026-11-20/GEOENCLOSURE_STANDARD/`（commit `67eb2af`）

回転楕円体・三軸楕円体の**数学的な採否**は、各研究リポジトリと当該証拠・裁定を参照してください。特に三軸楕円体の主矩形内陸の全域分類は未完了です。

## AI の利用

方法の着想は、著者と Claude との対話から生まれた。基準の本文と GeoEncloseReader のコードは、著者の指示のもとで AI（Claude、Anthropic）が起草した。v1.0 は Claude Code が査読した。ソフト部品（`package/`）の 1.0 は、著者の指示のもとで ChatGPT（OpenAI）が作り、Codex（OpenAI）が外部のソフト査読を行い、Claude が監査した。1.1 で足した部分と文書は Claude が書き、コードは Codex、途中の版は Claude Code も、文書は Gemini（Google）と Codex が査読した。安全の方針・引用・変更履歴・Issue の型は Claude Code が起草した。方法の命名、採用の判断、内容の責任は著者（古田 勝士、DAYBREAK）にある。
