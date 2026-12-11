# GeoEnclosure 実例（Worked Examples）

2026-11-26 JST · Judge 決定：各実例は次の **3点セット** で構成する。

| 3点 | 中身 | 必須ファイル（例） |
|---|---|---|
| **1. 検証方法** | 何を測るか（Measure）、どう包むか（Enclose）、どう符号を読むか（Read）、端の解析的な閉じ方、合否基準。**実行前に固定**する | `PLAN.md`、`DERIVATION.md`、`PLAN_INPUTS.json` |
| **2. 検証結果** | 符号台帳と被覆、得られた保証区間、独立検査の判定、監査記録。古典値との照合。数学的主張と到達状態を分けて書く | `SIGN_LEDGER.jsonl`、`RESULT.json`、`INDEPENDENT_CHECK.json`、監査記録へのリンク |
| **3. 再現コード** | 第三者が同じ結果を出し直せる一式。ビルド、実行、別系統の独立検査、ハッシュ | `build.sh`、`run_case.py`、`verify_certificate.py`、`src/`、`SHA256SUMS.txt` |

## 順序

検証方法の固定（事前登録）→ chat 監査 → Judge 実行承認 → 研究PCで実行 → 検証結果の登録 → chat 監査 → Judge 採否 → 公開。

## 一覧

| # | 実例 | 検証方法 | 検証結果 | 再現コード |
|---|---|---|---|---|
| 0（検算例） | マクローリン→ヤコビ分かれ目 | 固定済（4e52466、ブランチ `codex/macl-jacobi-interval-20261126`） | **採用**（53319d8、chat 監査 4e0a884、Judge 採用 2026-11-26）：e* ∈ [0.8126700106117429, 0.8126700106117432]、Ω²/(πGρ) ∈ [0.3742296747861903, 0.3742296747862011] | 固定済（束 SHA-256 da6a37be…7038） |
| 1 | 制限3体問題のラグランジュ点（μ ∈ [10⁻⁴, 1/2] で零はちょうど 5 つ） | 固定済（束 803a235、枝 claude-code/lagrange-points-20261208） | 正の束：GeoEnclosure 版 COVERED（5,370 回）、素朴版 BUDGET（5ea35bb、chat 監査 baacde8）。検算の束：両版 BUDGET（1ed7e54、chat 監査 7eb6f06）。**Judge 採用 2026-12-09（A1 相当）。公開：doi:10.5281/zenodo.25006930**（短報 Version 1.0 と再現一式、2026-12-09） | 同じ束 |
| 2 | ロッシュ限界（質量比 0 のロッシュ列で μ の最大はただ一つ。μ_max ∈ [0.09009299710, 0.09009299714]、距離の係数 ∈ [2.45517564465, 2.45517564488]） | 固定済（束 2e9dbbb、枝 claude-code/roche-limit-20261209。三つの版：素朴版、GeoEnclosure 版・最初、GeoEnclosure 版・修正後） | 正の束：素朴版 COVERED（41,112 回）、最初の版 BUDGET（未決 431,529 箱）、修正後の版 COVERED（969 回）（a819c22）。主張 3 は基準 6 が不成立で言わない。検算の束：solver COVERED、事前登録どおりの reader は UNCONFIRMED、修正した reader は VERIFIED（802c4a0）。**Judge 採用 2026-12-09。公開：doi:10.5281/zenodo.25021789**（短報 Version 1.0 と再現一式、2026-12-10） | 同じ束。検算の束は astra/roche-limit-check-20261209 @ 151f1f0 |
| 3 | 重力レンズの像の数（SIS＋外部せん断 γ。像は 4／2／3／1、3 像の領域は γ > 1/3 のときだけ） | 固定済（正の束 a125187、枝 claude-code/lens-image-count-20261210。検算の束 astra/lens-image-count-check-20261210 @ 698e5b5） | 正の束：GeoEnclosure 版 COVERED（M 563,852 回、T 1,874,392 回）、素朴版 BUDGET（未決 21.1%／73.0%）（6f1315e）。検算の束：COVERED／VERIFIED（378a75b。入口は判定だけ改訂）。**Judge 採用 2026-12-10。公開：doi:10.5281/zenodo.25046672**（短報 Version 1.0 と再現一式、2026-12-10） | 同じ束 |
| 4 | ロッシュ・ローブが開く順番（0 < μ < 1/2 で C₁ > C₂ > C₃ > C₄ = C₅、μ = 1/2 で C₂ = C₃） | 固定済（正の束 ee41074、枝 claude-code/roche-lobe-20261210。検算の束 astra/roche-lobe-check-20261210 @ 0bfc30d） | 正の束：全体 W で GeoEnclosure 版 COVERED（572 回）、素朴版 BUDGET（両端に届かず）。中ほど M で両方 COVERED（約 130〜590 倍）（f706bb2）。検算の束：COVERED／VERIFIED（7503d41）。**Judge 採用 2026-12-10。公開：doi:10.5281/zenodo.25047991**（短報 Version 1.0 と再現一式、2026-12-10） | 同じ束 |
| 5 | ブラックホールの影（カー、真横から。根は開区間で影の内 0、外 2、直線 α = −2r₊/a の上で 1） | 固定済（正の束 78bb497、枝 claude-code/bh-shadow-20261210。検算の束 astra/bh-shadow-check-20261210 @ a3846b5） | 正の束：GeoEnclosure 版 COVERED（3,089,598 回）、素朴版 BUDGET（未決 45%）（cca10bd）。検算の束：COVERED／VERIFIED（581c601）。直線は二つの束が独立に見つけた。**Judge 採用 2026-12-10。公開：doi:10.5281/zenodo.25049180**（短報 Version 1.0 と再現一式、2026-12-10） | 同じ束 |

## 実験数学（Experiments）

実例 1〜5 の次の段。答えが証明されていない問題を、一つのモデルと一つの数え方で囲み、結果は定理としてではなく問題提起として開く。失敗の記録も一緒に出す。作り手の違う束を二本立てにし、片方は外部の定理に頼らない筋道にする。

| # | 実験 | 正の束 | 検算の束 | 結果と公開 |
|---|---|---|---|---|
| 1 | 等質量の 1+N 共軌道衛星（N = 4 で答え合わせ、N = 6 は未知）。回転・鏡映・番号の付け替えで同じものを 1 類と数える | N = 6：astra/coorbital-n6-20261211 @ 8ceff02、結果 5450112。N = 4：astra/coorbital-n4-20261211 @ 08058d9、結果 878c565。素朴版と GeoEnclosure 版（鏡映対称性で次元を下げる） | muse/coorbital-check-20261211（v5 solver と v3 reader）、結果 90138ad。鏡映対称性の定理にも外部の隙間の下界にも頼らない（自前の下界 2π/(3N)） | 全部の束で N = 4 は 3 類（既知の答えと一致）、N = 6 は 3 類、未決 0、DIAGNOSTIC_ONLY。判定数は N = 4 で 2,396 対 253（約 9.5 倍）、N = 6 で 139,715 対 1,890（約 74 倍）。失敗の記録：検算の束の solver の v3 が正六角形を捨て、reader との食い違いで見つかった。**Judge 採用 2026-12-11。公開：doi:10.5281/zenodo.25084628**（短報 Version 1.0 と再現一式、2026-12-11） |

関連する記録：三軸楕円体の四本の零曲線（triaxial-four-curves/）。計算核を変えず、はかり方の変更だけで閉じた経過の記録で、論文 II（doi:10.5281/zenodo.24581453）として公開した。実例の番号には数えない。

**実例の条件（Judge 裁定 2026-11-26）**：GeoEnclosure の有効性を示すこと。素朴版と GeoEnclosure 版を同じ条件で両方実行して並べる。検算例 0 は正しさの確認で、Zenodo 短報としては保留。

候補（未着手）：マクローリン列の目印、ヤコビ→洋梨形、楕円への法線の本数、3軸楕円体のへそ点。記録は experimental-mathematics-ai-collaboration `docs/GEOENCLOSURE_WORKED_EXAMPLE_CANDIDATES_20261126.md`（e812e00）。
