# AMENDMENT_IDENTIFY — PLAN_INPUTS の identification の形の直し（2026-12-12）

## 何を見て直したか

研究 PC で identify が次のエラーで止まったという知らせと、その文面だけを見て直した。

```
File ".../identify.py", line 126, in <module>
    tol = inputs["identification"]["match_tolerance_rad"]
TypeError: string indices must be integers, not 'str'
```

solver と reader の結果の数は、この直しの判断には使っていない。

## 何が誤っていたか

N=7 の `PLAN_INPUTS.json` で、`identification` を説明の文字列で書いていた。
`identify.py` は N=6 の束と同じく、`identification` を辞書として
`match_tolerance_rad` を読む。人工の試しと入口は `identify()` 関数を
直接呼んでいたため、入力ファイルを読む経路を通らず、この形の誤りが
本番まで残った。作成者（Muse）の入力形式の誤りである。

## どう直したか

- `PLAN_INPUTS_v2.json` を新しく作った。元の `PLAN_INPUTS.json` との違いは
  `identification` だけである（機械的に照合済み。ほかの項目はすべて同一）。
  `identification` は辞書にし、`match_tolerance_rad` と元の説明文
  （`description`）を入れた。
- 元の `PLAN_INPUTS.json` はそのまま残した。
- `identify.py` は変更なし。候補・上限・ほかのコードも変更なし。

## 許容幅の値と理由

`match_tolerance_rad = 1e-6`（N=6 と同じ値）。

理由：この許容幅は、認証箱の集まりの包み（gap の下端・上端）を
候補の隙間列と比べるときに、包みを外側へ広げる余白である。
候補の隙間は残差 10⁻⁴⁰ 程度まで磨いてあり、真の根との差は
倍精度の丸めの範囲（10⁻¹⁵ 程度）に収まる。余白は包みの境目での
丸めを吸収するだけでよい。一方、異なる候補どうしの隙間列の差は、
最も近い型B60.55 と型C60.39 でも最大隙間で 0.156°
（約 2.7×10⁻³ rad）あり、1e-6 rad はその約2700分の1で、
型Bと型Cを取り違える余地はない。`identify()` 関数の既定値も
もともと 1e-6 で、人工の試しと入口はこの値で通っている。

## 実行の形

solver と reader は流し直さない。identify を一度だけ流す。
`RUN_PC.md` に追記した。
