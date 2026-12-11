# Dig 登録記録

- 研究 PC での受領確認 2026-12-11T10:21:34+09:00
- 受領物は Judge がこの会話に添付した、Muse の文献・計画・コードを収めた coorbital-check.zip。
- 受領 ZIP の SHA-256 は 51da0dc8dc20273ccec737f7259a1a8ceeecf58392f22538ed046673b1d8987c。
- 登録の裁定は cotaxxxx/experimental-mathematics-ai-collaboration 81cb0eb9484274b810ba9cd87325ff4c7fca2421。
- 一つの添付から、裁定で指定された段 0、1、2 の順に分けて登録した。Muse の10ファイルは受領時のバイト列を保存した。

## 修正前版

Judge 裁定 5e95f156d4f16a1ed66595a89747edc93fb8750f に基づき、上記の ZIP を Muse の修正前版として登録する。段 0〜2 のコミットで、添付とバイト単位で一致する10ファイルを参照できる。

| 段 | 内容 | コミット |
|---|---|---|
| 0 | 文献 | d522a7b444268d79a522fc9d1c21375164722292 |
| 1 | 計画、導出、固定入力 | a0cd728c9287b5f11ebcea97aac96a4d5fc6a676 |
| 2 | コード、実行手順 | b0e107133c9b39ea079f0617fc1b8671fe9bb48e |

先の対応で研究 PC の人工試験と入口確認を各一回実行した。人工試験の原票 c4b2fda0db055ddf939d80a7a3b5da0723d7abd4（終了コード 0）と入口確認の原票 3613a11387a6148f6422875a217aa0ab20494e63（終了コード 1）は、修正前のコードに対する実行記録として履歴に残す。

Muse の修正版は受領後に別のコミットへ登録する。修正版の人工試験と入口確認は、監査後に研究 PC で各一回実行する。

## 修正版 v3

- 研究 PC での受領確認 2026-12-11T11:51:51+09:00。
- Judge が添付した coorbital-check-v3.zip の SHA-256 は f6b08b106a23f159ab092f87a138f4810c4136ad17f07e8cfaaf857bd9e6e987。
- 展開して登録した15ファイルを受領 ZIP と照合した。本体4ファイルおよび ZIP 内の修正前4ファイルは修正前コミットの対応ファイルと一致した。
- 入口再実行と本番の承認は cotaxxxx/experimental-mathematics-ai-collaboration ca0e2fa15850fa46c53de2f1643c1e789438a072。

## 修正版 v5

- 研究 PC での受領確認 2026-12-11T12:48:26+09:00。
- Judge が添付した coorbital-check-v5.zip の SHA-256 は bb798014c5b505efff12a4d187fd5976c26a26de26408ab4e41d1c8f71c64835。
- 登録した19ファイルを受領 ZIP と照合した。ZIP 内の修正前 solver と導出は既存 v3 と一致した。
- 研究 PC での実行承認は cotaxxxx/experimental-mathematics-ai-collaboration 99436b6ea6729c12c7e92643c7eb863c1b10338b。
- 同定に使う reader 原票は a3e0f874b2501aeb34bde5f85ae67581d361dda8 の runs/v3/ 以下に固定した。
