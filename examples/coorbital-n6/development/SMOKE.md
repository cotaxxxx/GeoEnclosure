# 人工試験の初版の記録

コードを入口用に固定する前、人工問題を2判定で止めた。solver が1回の根箱試行と1回の分割で予算を使い切り、reader は保存された2判定をちょうど読み終えて「元の台帳が未完」として UNCONFIRMED を返した。初版の人工試験はこれを reader 自身の BUDGET と予期し、small budget という例外になった。初版の試験を synthetic0.py、同じ人工入力で復元した失敗の出力を synthetic0.log として保存した。初版の確認コマンドは束のルートから PYTHONPATH=. env --default-signal=INT python3 -B development/synthetic0.py <新しい出力先>。

改訂した人工試験は未完の台帳を読み終えた場合を UNCONFIRMED として確認し、別途、完了した台帳を2判定で読ませて reader 自身の BUDGET を検査する。実問題の入力・判定・予算を見て変更したものではない。
