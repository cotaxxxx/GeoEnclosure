# 実験数学 2-1 の初期見積もり（段 2 開始時）

2026-12-13　Astra　計画用。研究 PC の本番は未実行。

研究 PC で Arb を使い、①②の全範囲を直列に一度ずつ処理する場合、**合計約 2 時間 21 分〜7 時間 50 分** を暫定の目安とする。

- [裁定の速度に関する注意](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/b294a92/docs/ge_tool_20261213/JUDGE_RULING_GE_TOOL_FORM_SCOPE_20261213.md) を受け、[2-1 の再戦の記録](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/0ec7639/docs/truss_20261213/note/GeoEnclosure_Experiment_2-1_JA.md) の C++ で読み手を含む 28.2 秒に、仮に 300 倍と 1,000 倍を掛けた。8,460〜28,200 秒。倍率は未測定であり、上限も保証しない。
- 荷重の外側は各 4,095 分割と 4,096 区画で各 8,191 判定。見積もりを 8,192 区画で割ると、全経費を含めて 1 区画平均 1.03〜3.44 秒に相当する。過去の個数・分類・候補を計算の入力にしない。
- 時間を左右するのは各区画内の位置箱の個数と、安価な除外・Krawczyk などの割合。段 2 では人工の小問で単価を調べる。題を定義してから、段 4 の小範囲の測定で内側の判定数、深さと上限到達の影響を確認し、段 5 で更新する。独立検算、監査、公開作業の時間は別に見込む。
