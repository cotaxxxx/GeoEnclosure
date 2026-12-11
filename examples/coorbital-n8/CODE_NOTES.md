# N=8 実装と人工試験

事前登録 1b4fc1e12611c900b6bac9750bab12d2d31962d6。計画・入力・導出をそのまま使用。DIAGNOSTIC_ONLY。Geo 版は文献の対称性定理に依存。

## 構成

- interval.py と forces.py は N=7 v2 の固定小数点算術（分母の倍率を追加）と二通りの力の組立。geometry.py は偶奇に応じた地図、原点と向きの変換。
- certify.py は Krawczyk、未決箱からの Newton、試行と類の区別。campaign.py は空の代表集合から始める。試行は訪問レコード内に順に収め、HALT は試行の途中、LIMIT は格子・深さの停止。各代表を最初に登録した試行の A 箱を以後の帰属に使う。
- reader は Newton 更新の軌道を再現しない。記録された種の位置・更新回数の範囲を調べ、両精度で格子化した証明書が完全一致することまで要求する。精度差で端点が違えば安全側の UNCONFIRMED となり得る。reader での追加二分は葉の帰属・排除を読み直すため。ソルバーは総数を常に null とし、完了した木の reader VERIFIED だけが count を与える。地図、算術、判定関数を共有する。
- 研究 PC の出力は identity.json、environment.json、ledger.jsonl.gz、result.json。判定内訳・残り体積は result.json の decision、台帳の SHA-256・バイト数・行数は ledger。生産未完なら部分検査のみ。入口と本番は別段階。

## 既知入力での試験

Python 3.12.16、mpmath 1.3.0、NumPy 2.3.5。単一スレッド設定、env --default-signal=INT。数表の候補を一切渡さず各版で探索した。表の判定は訪問節と証明書試行の合計。各行とも生産 COVERED、読み直し VERIFIED。

|入力|素朴 判定|Geo 判定|各版で読めた類数|
|---|---:|---:|---:|
|人工線形 8|2|4|1|
|既知 Newton 3|395|49|3|
|既知 Newton 4|2,769|384|3|

各小予算は BUDGET → PARTIAL_VERIFIED、総数 null。各束の改変・小予算 reader 試験は 54 件。追加二分では両子成功を受理、片子失敗を拒否。生産と読直の圧縮台帳および集計は synthetic_results/。既知 Newton 4 の Geo は全 41 回の同類再認定を新類に加算しなかった。smoke_results.json では人工線形 Geo の予算 2,3,4 で A 認定直後の中断、完了境界、gzip の読直を検査。Newton の再呼出しを禁止しても読めることを確認した。両 CLI の --help による import と引数解析も確認。作業機では N=8 の Newton 全域探索をしない。

## 初版の失敗と修正

初回の総合試験は FAIL。development/v1_linear_assertion.tar.gz に当時のコード・入力・原票を保存。線形 Geo で V が C1 を登録すると E は縮約直後に C1 に包含された。重複証明書の作成を必須とした試験の期待が誤りだった。synthetic.py の検査だけを直し、V と E 双方の帰属が C1 で新規登録が一度だけであることを要求した。既知 Newton 入力では実際の重複証明書の発生も検査。人工試験を再実施して PASS、初回と全 24 本の台帳がバイト単位で同一。計算コード・条件は不変。入口はこの修正後に初めて行う。

人工試験の再現は出力先が未作成の別コピーで synthetic.py、smoke.py を各起動する。入口の再測定や本番を伴わない。
