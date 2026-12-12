# 実験数学 2-1 ｜ 独立文献調査（文献のみ）

2026-12-13 JST · Astra · TRUSS_2_1_PRIMARY_PREREG_APPROVAL
[裁定](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/c9cd52c8c1015b1d5db9be511b0622d15347628e/docs/truss_20261213/JUDGE_RULING_EXPERIMENT_2_1_SCOPE_ROLES_20261213.md) ・ [依頼](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/c9cd52c8c1015b1d5db9be511b0622d15347628e/docs/truss_20261213/REQUEST_ASTRA_TRUSS_2_1_PRIMARY_20261213.md)

## 続行の判断

平面二ばねで荷重から全配置を求める逆問題、安定性の境界を図にする仕事、非対称変形を許すトラスの全釣合経路の数値計算が既にある。
今回の停止条件は、平面二ばねまたは対応する二自由度トラスで、二成分の荷重の各領域にわたり区間演算で全解数を確かめた地図の確認とした。
下記の検索で該当例は確認できなかったので事前登録へ進む。全論文の全文を精査したわけではなく、先取性も文献の不存在も主張しない。後で該当例が判明すれば Judge に戻す。

## 指定文献と追加調査

- T. M. Pigoski & J. Duffy (1995), “An Inverse Force Analysis of a Planar Two-Spring System”, J. Mechanical Design 117(4), 548–553. [DOI](https://doi.org/10.1115/1.2826717) ・ [公開抄録](https://yetl.yabesh.ir/yetl1/handle/yetl/115671)。共通の可動節点に既知の力を与え全配置を求める閉形式の逆解析。解について報告あり（抄録、本文同頁範囲）。
- R. Hines, J. Duffy & E. J. F. Primrose (1996), “Inverse analysis of a planar two-spring system”, J. Robotic Systems 13(10), 679–684. [書誌](https://dblp.uni-trier.de/db/journals/jfr/jfr13.html) ・ [抄録の転載](https://scispace.com/papers/inverse-analysis-of-a-planar-two-spring-system-exvef90zpx)。角度を用いた代数的な逆解析。解について報告あり（同抄録、本文同頁範囲）。
- R. Hines, D. Marsh & J. Duffy (1998), “Catastrophe Analysis of the Planar Two-Spring Mechanism”, Int. J. Robotics Research 17(1), 89–101. [出版社抄録](https://journals.sagepub.com/doi/10.1177/027836499801700108)。逆問題を解かずに安定性の変化する軌跡を描く。境界図そのものは先行する。抄録からは、各荷重区画での零の一意性と残域除外を区間で検証したかは確認できない。
- Z. Gáspár, G. Domokos & I. Szeberényi (1997), “A parallel algorithm for the global computation of elastic bar structures”, CAMES 4(1), 55–68. [誌面の抄録](https://cames.ippt.gov.pl/index.php/cames/article/view/1413)。準静荷重の弾性棒構造を大域的に計算し初期配置と連結しない平衡も扱う。計算法の所在に限り、成績比較はしない。
- 追加で L. Kwasniewski (2009), “Complete equilibrium paths for Mises trusses”, Int. J. Non-Linear Mechanics 44(1), 19–26. [DOI](https://doi.org/10.1016/j.ijnonlinmec.2008.08.011) ・ [出版社抄録](https://www.sciencedirect.com/science/article/abs/pii/S0020746208001546)。二自由度で非対称変形を含めて非線形方程式を数値的に解き、釣合経路と安定性を調べる。今回と全く同じ荷重・構成則・対象領域とは仮定しない。
- 関連する大域計算は G. Domokos & Z. Gáspár (1995), [A Global, Direct Algorithm for Path-Following and Active Static Control of Elastic Bar Structures](https://doi.org/10.1080/08905459508905251) にもある。パラメータ空間での区分線形補間を用いる。

## 調査の範囲と申告

一般検索・出版社・書誌索引・arXiv 全文検索を使用。英語で planar two-spring / two-bar truss / von Mises truss に inverse force, complete equilibrium paths, all equilibria, catastrophe, interval arithmetic, interval analysis, verified computation, interval Newton, Krawczyk, parameter space を組み合わせ、日本語でもトラス・二自由度・釣合経路・全解・精度保証計算を検索。区間で入力の不確かさを表す研究は、領域内の全解を隔離・除外する記載を要確認とした。書誌と入手できた抄録を主に判定し、有料本文だけにある情報は未確認。

依頼時に本設定の解数・位置の一覧、区画別の答え、指定文献の報告個数を既知の入力として持っていない。検索結果の個数記述は可能な限り伏せて閲覧した。代数方程式の次数の記述は目にした。次数から実配置の個数は推定しない。依頼で指定の入口の山形は既知。監査の下見・検算枝を閲覧せず、候補探索・表作成・本番計算をしていない。数値との照合は結果後の監査に残す。
