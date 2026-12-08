# 導出：制限3体問題のラグランジュ点（素朴版と GeoEnclosure 版）

2026-12-08 JST · DIAGNOSTIC_ONLY · 作る側（Claude Code）の導出。chat の監査待ち

この文書は、[PLAN.md](PLAN.md) が使う式・補題・定数をすべて導出つきで書く。数値の診断から選んだ定数はない。主張の範囲は $\mu\in[10^{-4},1/2]$ である。

## 0. 記号

二つの天体を $P_1=(-\mu,0)$（質量 $m_1=1-\mu$）、$P_2=(1-\mu,0)$（質量 $m_2=\mu$）に置く。$z=(x,y)$ とし、

$$u=x+\mu,\qquad v=x-1+\mu=u-1,\qquad r_1=\sqrt{u^2+y^2},\qquad r_2=\sqrt{v^2+y^2},$$

$$\Omega(x,y;\mu)=\tfrac12(x^2+y^2)+\frac{1-\mu}{r_1}+\frac{\mu}{r_2}.$$

$|P_1-P_2|=1$、$|P_1|=\mu\le1$、$|P_2|=1-\mu\le1$、$m_1P_1+m_2P_2=0$ である。微分すると

$$\Omega_x=x-\frac{(1-\mu)u}{r_1^3}-\frac{\mu v}{r_2^3},\qquad \Omega_y=y-\frac{(1-\mu)y}{r_1^3}-\frac{\mu y}{r_2^3}, \tag{0.1}$$

$$\Omega_{xx}=1-(1-\mu)\Bigl(\frac1{r_1^3}-\frac{3u^2}{r_1^5}\Bigr)-\mu\Bigl(\frac1{r_2^3}-\frac{3v^2}{r_2^5}\Bigr),\quad
\Omega_{yy}=1-(1-\mu)\Bigl(\frac1{r_1^3}-\frac{3y^2}{r_1^5}\Bigr)-\mu\Bigl(\frac1{r_2^3}-\frac{3y^2}{r_2^5}\Bigr),$$

$$\Omega_{xy}=\frac{3(1-\mu)uy}{r_1^5}+\frac{3\mu vy}{r_2^5}. \tag{0.2}$$

ベクトルで書くと $\nabla\Omega(z)=z-m_1\dfrac{z-P_1}{r_1^3}-m_2\dfrac{z-P_2}{r_2^3}$。「零」は $\nabla\Omega=0$ の解で、平面から $P_1,P_2$ を除いた集合の中で数える。

## 1. 共通の補題

以下の三つは素朴版と GeoEnclosure 版が同じ形で使う。

### 補題 S（対称性）

$\Omega(x,-y;\mu)=\Omega(x,y;\mu)$。したがって $z=(x,y)$ が零なら $\bar z=(x,-y)$ も零である。

*帰結.* $x$ 軸について対称な集合 $X$（$z\in X\Rightarrow\bar z\in X$）の中に零がちょうど一つなら、その零は $x$ 軸上にある（$\bar z$ も $X$ の零なので $\bar z=z$）。

### 補題 F（遠方）

$\mu\in[0,1]$、$|z|=\rho\ge2$ なら $z\cdot\nabla\Omega\ge2>0$。特に $|z|\ge2$ に零はない。

*証明.* $z\cdot\nabla\Omega=\rho^2-m_1\dfrac{z\cdot(z-P_1)}{r_1^3}-m_2\dfrac{z\cdot(z-P_2)}{r_2^3}$。Cauchy–Schwarz で $|z\cdot(z-P_i)|\le\rho\,r_i$、また $r_i\ge\rho-|P_i|\ge\rho-1\ge1$。よって

$$z\cdot\nabla\Omega\ \ge\ \rho^2-\frac{m_1\rho}{r_1^2}-\frac{m_2\rho}{r_2^2}\ \ge\ \rho^2-\frac{\rho}{(\rho-1)^2}\ \ge\ \rho^2-\rho=\rho(\rho-1)\ \ge\ 2 .\qquad\blacksquare$$

### 補題 N（天体の近く）

$j\in\{1,2\}$、もう一方を $k$ とする。$0<\varrho<1$、$0<r_j\le\varrho$ なら、$e=(z-P_j)/r_j$ について

$$e\cdot\nabla\Omega\ \le\ \Bigl(1+\frac{2m_k}{(1-\varrho)^3}\Bigr)r_j-\frac{m_j}{r_j^2}. \tag{1.1}$$

特に $\bigl(1+2m_k/(1-\varrho)^3\bigr)r_j^3<m_j$ なら $e\cdot\nabla\Omega<0$ で、$z$ は零でない。

*証明.* $T(w)=w-m_k\dfrac{w-P_k}{|w-P_k|^3}$ と置くと $\nabla\Omega(z)=T(z)-m_j\dfrac{z-P_j}{r_j^3}$、したがって $e\cdot\nabla\Omega=e\cdot T(z)-m_j/r_j^2$。

(i) $T(P_j)=0$。実際 $|P_j-P_k|=1$ なので $T(P_j)=P_j-m_k(P_j-P_k)$。$j=1$ なら $(-\mu,0)-\mu(-1,0)=0$、$j=2$ なら $(1-\mu,0)-(1-\mu)(1,0)=0$。

(ii) $n=(w-P_k)/|w-P_k|$、$s=|w-P_k|$ とすると $DT(w)=I-\dfrac{m_k}{s^3}\bigl(I-3nn^{\mathsf T}\bigr)$。これは対称行列で、固有値は $n$ 方向に $1+2m_k/s^3$、直交方向に $1-m_k/s^3$。$a\ge0$ で $|1-a|\le1+2a$ だから、作用素ノルムは $\|DT(w)\|=1+2m_k/s^3$。

(iii) $P_j$ から $z$ への線分上の点 $w$ は $|w-P_j|\le r_j\le\varrho$ を満たすので $s=|w-P_k|\ge1-\varrho>0$。平均値の不等式から

$$|T(z)|=|T(z)-T(P_j)|\le\Bigl(1+\frac{2m_k}{(1-\varrho)^3}\Bigr)r_j .$$

$e\cdot T(z)\le|T(z)|$ と合わせて (1.1) を得る。$\blacksquare$

### 補題 N の二つの適用（定数）

**N1（大きい天体）.** $\mu\in[0,1/2]$、$0<r_1\le1/3$ なら零でない。
$j=1$、$m_k=\mu\le1/2$、$\varrho=1/3$：$1+\dfrac{2\mu}{(2/3)^3}=1+\dfrac{27\mu}{4}\le\dfrac{35}{8}$。よって $\bigl(1+\tfrac{27\mu}4\bigr)r_1^3\le\dfrac{35}{8}\cdot\dfrac1{27}=\dfrac{35}{216}<\dfrac12\le1-\mu=m_1$。

**N2（小さい天体）.** $\mu\in(0,1]$、$0<r_2\le1/10$ かつ $4r_2^3\le\mu$ なら零でない。
$j=2$、$m_k=1-\mu\le1$、$\varrho=1/10$：$1+\dfrac{2(1-\mu)}{(9/10)^3}\le1+\dfrac{2000}{729}=\dfrac{2729}{729}<4$（$4\cdot729=2916>2729$）。よって $r_2>0$ から $\dfrac{2729}{729}r_2^3<4r_2^3\le\mu=m_2$。

実行器は一般の入力に対して N1 の不等式 $\bigl(1+\tfrac{27}{4}\mu_{\max}\bigr)/27<1-\mu_{\max}$ を有理数で確かめてから始める（主張の範囲では上の計算のとおり成り立つ）。

### 領域

$$\mathrm{FAR}=\{x^2+y^2\ge4\},\qquad \mathrm{NEAR}_1=\{r_1^2\le1/9\},\qquad \mathrm{NEAR}_2(\mu)=\{r_2^2\le1/100,\ 16\,(r_2^2)^3\le\mu^2\}.$$

補題 F・N1・N2 により、これらの中に零はない（$P_1,P_2$ 自身は数える集合に入らない）。条件はどれも $x,y,\mu$ の有理係数多項式の不等式で、箱の頂点の有理数だけで厳密に判定できる（§7.2）。正方形 $[-2,2]^2$ の外は FAR に含まれる。残りが「コンパクトな領域」で、箱で扱う。

## 2. $\mu$ が小さいときの $L_1$・$L_2$ の扱い

古典的な展開では、$L_1$・$L_2$ と $P_2$ の距離は $r_H=(\mu/3)^{1/3}$ として $\gamma=r_H\bigl(1\mp r_H/3+O(r_H^2)\bigr)$ である（たとえば Murray & Dermott, *Solar System Dynamics*, 1999, 第3章。ここでは背景として引くだけで、証明には使わない）。

N2 の半径は $\min\{1/10,(\mu/4)^{1/3}\}$ で、$(\mu/4)^{1/3}=(3/4)^{1/3}r_H\approx0.9086\,r_H$。つまり N2 は Hill の尺度に比例して縮み、$L_1$・$L_2$ のすぐ内側（距離の約 9 割）までを解析で閉じる。補題 N の評価は、(i) の打ち消し（$T(P_2)=0$、すなわち遠心力と大きい天体の引力の釣り合い）を使うので $r_2^3\lesssim\mu$ の尺度まで届く。打ち消しを使わない評価では $r_2^2\lesssim\mu$ までしか届かない。

範囲の下端 $\mu=10^{-4}$ では N2 の半径は $(2.5\times10^{-5})^{1/3}\approx0.0292$、$L_1$ までの距離は上の展開で約 $0.0318$。隙間は約 $0.0026$ で、箱の二分で分解できる大きさである。$\mu\to0$ の極限を扱う Hill の尺度の補題は、裁定のとおり扱わない。

箱の $\mu$ 方向については、$P_2$ の近くで $\nabla\Omega$ が $\mu$ に敏感になる（$\partial_\mu\nabla\Omega$ に $1/r_2^2$ が現れる）。これを二分の向きの規則に入れる（§7.3）。規則は両版に共通で、(0.1)(0.2) の大きさの事前評価だけから決める。

## 3. 一意性の判定（Krawczyk 法）

$F=(F_1,\dots,F_n)$（$n=1$ か $2$）を、箱 $X=c+[-w,w]^n$ と $\mu\in M$ の上で $C^1$ とする。次が与えられたとする。

- $\Phi$：$F(c,\mu)\in\Phi$（すべての $\mu\in M$）となる区間ベクトル
- $A$：$\partial F_r/\partial z_s(z,\mu)\in A_{rs}$（すべての $z\in X$、$\mu\in M$）となる区間行列
- $Y$：任意の実行列

$E=I-YA$（区間行列）、$e_r=\max|(Y\Phi)_r|$、$\theta_r=\sum_s\max|E_{rs}|$ と置く。

**補題 K.** すべての行 $r$ で

$$e_r+w\,\theta_r\le w/2 \tag{3.1}$$

なら、各 $\mu\in M$ に対し $F(\cdot,\mu)$ の零が $X$ の中にちょうど一つあり、それは $c+\prod_r[-(e_r+w\theta_r),\,e_r+w\theta_r]\subset c+[-w/2,w/2]^n$ に入る。

*証明.* $\mu\in M$ を固定し $g(z)=z-YF(z,\mu)$ と置く。$z,z'\in X$ に対し、成分ごとの平均値の定理（$X$ は凸）で $F_r(z)-F_r(z')=\nabla F_r(\xi_r)\cdot(z-z')$、$\xi_r\in X$。行 $\nabla F_r(\xi_r)$ を並べた行列 $\tilde A$ は $A$ に属し、

$$g(z)-g(z')=(I-Y\tilde A)(z-z'),\qquad \|I-Y\tilde A\|_\infty\le\max_r\theta_r\le\tfrac12 .$$

((3.1) と $e_r\ge0$ から $\theta_r\le1/2$。) また $g(z)-c=-YF(c,\mu)+(I-Y\tilde A)(z-c)$ の第 $r$ 成分の絶対値は $e_r+w\theta_r\le w/2$ 以下なので $g(X)\subset X$。$g$ は $X$ 上の縮小写像で、不動点 $z^*$ がちょうど一つある。$\|I-Y\tilde A\|_\infty<1$ から $Y\tilde A$ は正則、したがって $Y$ も正則で、$g(z)=z\iff F(z,\mu)=0$。位置の主張は $z^*=g(z^*)$ に上の評価を使えば出る。$\blacksquare$

$Y$ は中心での Jacobi 行列の近似逆を浮動小数で作るが、補題は $Y$ の作り方によらない。(3.1) の左辺は、$Y$ の成分（浮動小数は有理数）と $\Phi$・$A$ の端点（同じく有理数）から有理数の演算で厳密に計算する。

## 4. 素朴版が測るもの

式 (0.1) の $(\Omega_x,\Omega_y)$ を、書かれたとおりの順序で区間演算に通す（自然な区間拡張）。

- **箱の符号.** 箱 $B=[x]\times[y]\times[\mu]$ の上で $\Omega_x$ の区間か $\Omega_y$ の区間が 0 を含まなければ、$B$ に零はない。
- **管.** 5 点すべてに、$F=(\Omega_x,\Omega_y)$、$A=$ 式 (0.2) の自然な区間拡張で補題 K を使う。
- 対称性と式の整理は使わない。下半面 $y<0$ も上半面と同じように箱で覆う。

$r_1^2$ か $r_2^2$ の区間の下端が正でない箱は「評価できない」として二分に回す。

## 5. GeoEnclosure 版が測るもの

### 5.1 対称性で $y$ を外に出す

(0.1) から

$$\Omega_y=y\,G,\qquad G=1-\frac{1-\mu}{r_1^3}-\frac{\mu}{r_2^3}. \tag{5.1}$$

$x$ 軸上では $\Omega_y$ は恒等的に 0 で、情報を持たない。$y$ を外に出すと、軸上と軸外が別の問題に分かれる。

### 5.2 式の整理：$\mu(1-\mu)$ を外に出す

$u=x+\mu$、$v=x-1+\mu$ を (0.1) に入れて $x$ でまとめると

$$\Omega_x=x\Bigl(1-\frac{1-\mu}{r_1^3}-\frac{\mu}{r_2^3}\Bigr)-\frac{(1-\mu)\mu}{r_1^3}+\frac{\mu(1-\mu)}{r_2^3}
= x\,G+\mu(1-\mu)\Bigl(\frac1{r_2^3}-\frac1{r_1^3}\Bigr). \tag{5.2}$$

**補題 A（軸外）.** $0<\mu<1$、$y\ne0$ のとき

$$\nabla\Omega(x,y)=0\iff Q_1=Q_2=0,\qquad Q_1=u^2+y^2-1,\quad Q_2=v^2+y^2-1 .$$

*証明.* $y\ne0$ なので (5.1) から $\Omega_y=0\iff G=0$。このとき (5.2) から $\Omega_x=0\iff\mu(1-\mu)(r_2^{-3}-r_1^{-3})=0\iff r_1=r_2$。$r_1=r_2=r$ なら $G=1-1/r^3$ なので $G=0\iff r=1$。逆も同じ計算でたどれる。$\blacksquare$

$Q_1,Q_2$ は多項式で、平方根も割り算もいらない。$\mu\to0$ で $\nabla\Omega$ は円 $r_1=1$ の上で $O(\mu)$ まで小さくなるが、(5.2) で $\mu(1-\mu)$ を外に出したあとの $Q_1,Q_2$ にはその縮退がない。

補題 A から軸外の零は $Q_1-Q_2=2u-1=0$、すなわち $x=\tfrac12-\mu$、$y^2=\tfrac34$ の 2 点 $L_{4,5}=(\tfrac12-\mu,\pm\tfrac{\sqrt3}2)$ に限る。これは古典的な証明そのものである。台帳はこの事実を箱の符号として記録する。

### 5.3 軸上

$y=0$ では $\Omega_y=0$ で、零の条件は $\varphi(x;\mu)=0$ だけになる。ここで

$$\varphi(x;\mu)=\Omega_x(x,0;\mu)=x-\frac{(1-\mu)\,\sigma_1}{u^2}-\frac{\mu\,\sigma_2}{v^2},\qquad \sigma_1=\operatorname{sgn}u,\ \sigma_2=\operatorname{sgn}v, \tag{5.3}$$

$$\varphi'(x;\mu)=1+\frac{2(1-\mu)}{|u|^3}+\frac{2\mu}{|v|^3}>0 . \tag{5.4}$$

（$\frac{d}{du}\bigl(\sigma_1u^{-2}\bigr)=-2/|u|^3$ による。）三つの区間 $I_3=(-\infty,-\mu)$、$I_1=(-\mu,1-\mu)$、$I_2=(1-\mu,\infty)$ のそれぞれで $(\sigma_1,\sigma_2)=(-,-),(+,-),(+,+)$ である。

$\varphi$ に $u^2v^2>0$ を掛けると、符号が同じ五次多項式になる：

$$p_i(x;\mu)=x\,u^2v^2-(1-\mu)\sigma_1v^2-\mu\,\sigma_2u^2 . \tag{5.5}$$

実行器の計算核は (5.3)(5.4) を使う。独立検査は (5.5) の符号を整数の演算で読む（別の式）。

### 5.4 箱と管の判定

上半面の箱 $B=[x]\times[y]\times[\mu]$（$y\ge0$）について：

- **軸外の部分**（$B\cap\{y>0\}$）：$Q_1$ の区間か $Q_2$ の区間が 0 を含まなければ、補題 A により零はない。
- **軸上の部分**（$y$ の下端が 0 の箱だけ）：$[x]\times[\mu]$ の上で $u$、$v$ の符号が定まり、$\varphi$ の区間が 0 を含まなければ、零はない。
- 軸に触れる箱は両方、触れない箱は軸外の判定だけで「零なし」とする。

下半面は補題 S により上半面の鏡像で、箱を作らない。

管：

- **$L_4$**：$F=(Q_1,Q_2)$、$A=\begin{pmatrix}2u&2y\\2v&2y\end{pmatrix}$ で補題 K。箱が軸に触れないこと（$y$ の下端 $>0$）を確かめるので、補題 A により $X$ の中の零はちょうど一つ。$L_5$ はその鏡像。
- **$L_1,L_2,L_3$**：箱 $X=[c-w,c+w]\times[-w,w]$。(a) $[c-w,c+w]\times M$ の上で $u,v$ の符号が定まり、$F=\varphi$、$A=\varphi'$（$n=1$）で補題 K が成り立つ。(b) $[c-w,c+w]\times[0,w]\times M$ の上で $Q_1$ か $Q_2$ の区間が 0 を含まない。(a) から軸上の零はちょうど一つ、(b) と補題 A・S から軸外の零はない。

## 6. 台帳から主張へ

一つの版の台帳が次を満たすとする（[PLAN.md](PLAN.md) の合否基準。両版に共通）。

1. **被覆.** 各 $\mu$ の帯 $[a_j,a_{j+1}]$ について、葉の箱が根の箱 $[-2,2]\times[0,2]$ と $[-2,2]\times[-2,0]$ を隙間なく敷き詰める（GeoEnclosure 版の下半面は補題 S による鏡像の 1 行）。帯の合併は $[10^{-4},1/2]$。
2. **葉の種類.** どの葉も FAR、NEAR₁、NEAR₂、EXCL（符号で零なし）、TUBE$(i)$ のどれか。
3. **管.** $i=1,\dots,5$ のそれぞれについて、管の区切り $(M,X)$ が $\mu$ の範囲全体を敷き詰め、各区切りで「各 $\mu\in M$ に対し $X$ の中の零がちょうど一つ」。TUBE$(i)$ の葉 $B$ は、$\mu$ の区間が正の長さで重なるすべての区切りについて $B$ の $(x,y)$ の箱が $X$ に含まれる。
4. **分離.** $i\ne k$ で $\mu$ の区間が交わる区切りどうしは、$X$ が交わらない。
5. **接続.** 同じ $i$ の隣り合う区切り $(M,X)$、$(M',X')$ について、補題 K の位置の箱 $K\subset X$、$K'\subset X'$ が $K\subset X'$ または $K'\subset X$ を満たす。
6. **同定.** $i=1,2,3$：$X$ は $x$ 軸対称で、$X$ の $x$ の範囲はすべての $\mu\in M$ で区間 $I_i(\mu)$ の内部にある。$i=4,5$：$X$ は軸に触れず、すべての $\mu\in M$ で点 $(\tfrac12-\mu,\pm\tfrac{\sqrt3}2)$ を含む。

**結論.** すべての $\mu\in[10^{-4},1/2]$ で、零は平面から二天体を除いた集合にちょうど 5 つあり、$I_3,I_1,I_2$ に一つずつと $(\tfrac12-\mu,\pm\tfrac{\sqrt3}2)$ である。

*証明.* $\mu$ を固定する。$[-2,2]^2$ の外は補題 F で零なし。中の点は 1 により $\mu$ を含む葉に入る。2 と補題 F・N1・N2・箱の符号から、零は TUBE の葉にしかなく、3 によりある区切りの $X$（$M\ni\mu$）に入る。その $X$ の中の零は一つだけである。$\mu$ が二つの区切りの共有端点のとき、5 により一方の零 $z\in K\subset X'$ はもう一方の箱 $X'$ の零でもあるので、二つの箱の零は同じ点である。よって各 $i$ につき零はちょうど一つで、4 により異なる $i$ の零は異なる。合わせてちょうど 5 つ。6 と補題 S の帰結から $i=1,2,3$ の零は軸上にあり、区間 $I_i$ に入る。$(\tfrac12-\mu,\pm\tfrac{\sqrt3}2)$ は $u=\tfrac12$、$v=-\tfrac12$、$r_1=r_2=1$ を (0.1) に入れると零だとわかるので、6 と一意性から $i=4,5$ の零はこの 2 点である。$\blacksquare$

## 7. 区間演算・有理数の判定・二分の規則（両版共通）

### 7.1 区間演算と丸め

計算核は IEEE 754 binary64 で動く。$+,-,\times,\div,\sqrt{\ }$ は最近接丸めで正しく丸められるので、真の値は計算値の両隣の浮動小数の間にある。各演算のあと、下端を `nextafter(·,−∞)`、上端を `nextafter(·,+∞)` で 1 つずつ外へ動かす（結果が厳密な場合も動かす）。これで得る区間は真の値域を含む。前提は、融合積和（FMA）への縮約がないこと、評価が binary64 のまま行われること（`FLT_EVAL_METHOD==0`）、丸めモードが最近接であること。`build.sh` はコンパイルの切り替え（`-ffp-contract=off -fno-fast-math`）を固定し、実行器は起動時にこの三つを確かめる。非有限の値が出た評価は「評価できない」とする。

二乗は $[a,b]^2$ を、0 を挟むとき $[0,\max(a^2,b^2)]$ とする通常の区間の二乗で、両版に共通。$r^{-3}$ は $s=r^2$ から $1/(s\sqrt s)$、$r^{-5}$ は $1/(s^2\sqrt s)$ で作る。

箱の頂点は有理数である。$x,y$ の頂点は二進有理数で binary64 に厳密に入る。$\mu$ の頂点は一般に入らないので、下端を下へ、上端を上へ丸めた浮動小数を計算核に渡す（有理数との大小を厳密に比べて決める）。計算核は少し大きい箱を評価するので、結論は元の箱について正しい。

### 7.2 領域の厳密な判定

箱 $B=[x_0,x_1]\times[y_0,y_1]\times[\mu_0,\mu_1]$（頂点は有理数）に対して、$u\in[x_0+\mu_0,x_1+\mu_1]$、$v=u-1$。区間 $[a,b]$ の二乗の最大は $\max(a^2,b^2)$、最小は $0\in[a,b]$ なら 0、そうでなければ $\min(a^2,b^2)$。

- $B\subset\mathrm{FAR}\iff\min x^2+\min y^2\ge4$
- $B\subset\mathrm{NEAR}_1\Leftarrow\max u^2+\max y^2\le1/9$
- $B\subset\mathrm{NEAR}_2\Leftarrow R:=\max v^2+\max y^2\le1/100$ かつ $16R^3\le\mu_0^2$

（NEAR は $u$ と $\mu$ を独立に動かした十分条件。各 $\mu\in[\mu_0,\mu_1]$ の切り口で $B$ の点は領域に入る。）

### 7.3 二分の向き

箱の幅を $w_x,w_y,w_\mu$ とし、点数 $(w_x,\ w_y,\ S\,w_\mu)$ の最大の向きを二分する（同点は $x,y,\mu$ の順）。$S$ は、$\nabla\Omega$ の $\mu$ への敏感さと位置への敏感さの比の事前評価である。(0.1) を $\mu$ で微分すると、$\partial_\mu u=\partial_\mu v=1$ から

$$\partial_\mu\nabla\Omega=\frac{z-P_1}{r_1^3}-\frac{z-P_2}{r_2^3}-m_1\,\partial_x\frac{z-P_1}{r_1^3}-m_2\,\partial_x\frac{z-P_2}{r_2^3},$$

$$|\partial_\mu\nabla\Omega|\le\underbrace{\frac1{r_1^2}+\frac1{r_2^2}}_{\mathcal A}+\underbrace{\frac{2m_1}{r_1^3}+\frac{2m_2}{r_2^3}}_{\mathcal B},\qquad \|D\nabla\Omega\|\le1+\mathcal B .$$

（$\|D\,(w/|w|^3)\|=2/|w|^3$ を使った。）そこで

$$S=\frac{\mathcal A+\mathcal B}{1+\mathcal B}$$

を箱の中心で計算する。ただし $r_1$ は $1/3$ で、$r_2$ は $\tau_j$ で下から切る（$\tau_j$ は帯 $j$ の下端 $a_j$ について $2^{-s}\le1/10$ かつ $4\cdot2^{-3s}\le a_j$ を満たす最大の $2^{-s}$。N2 の半径の内側では比を増やさないため）。$S$ は binary64 の $+,-,\times,\div,\sqrt{\ }$ だけで計算するので、IEEE 754 に従う機械で同じ値になる。$S$ は箱の割り方を決めるだけで、厳密さには関わらない（どんな割り方でも §6 の条件は割り方によらず検査できる）。$P_2$ から離れた所では $S$ は 1 程度、Hill の尺度 $r_2\approx r_H$ では $S\approx\mathcal A/9\approx0.23\,\mu^{-2/3}$ で、これは $|d\gamma/d\mu|\approx\gamma/(3\mu)$ と同じ大きさである。

### 7.4 管の中心と幅

中心 $c$ は厳密さに関わらない（補題 K が後で確かめる）。再現できるように決め方を固定する。$\mu_m$ を $M$ の中点の浮動小数とする。

- $L_1,L_2,L_3$：$\varphi(\cdot;\mu_m)$ の浮動小数の値の符号で、区間 $[-\mu_m,1-\mu_m]$、$[1-\mu_m,2]$、$[-2,-\mu_m]$ をそれぞれ 60 回二分する（(5.4) により $\varphi$ は増加）。最後の中点を $2^{-40}$ の格子に丸める。$c_y=0$。
- $L_4,L_5$：$c_x$ は $\tfrac12-\mu_m$ を $2^{-40}$ の格子に丸めた値、$c_y=\pm\lfloor\sqrt3\cdot2^{39}\rfloor/2^{40}$。

幅は、中心での $e=\max_re_r$ を先に計算し、$4e\le w$ を満たす最小の $w=2^{-k}$（$3\le k\le30$ に切る）とする。(3.1) は $e\le w/2$ を必要とするので、$e\le w/4$ として残りの $w/4$ を縮小の項 $w\theta$ に充てる、という事前の割り当てである。この $w$ で (3.1) が成り立たなければ $M$ を二分する。

## 8. 古典との照合（主張ではなく検算）

1. **正三角形の 2 点.** §6 の同定で、$i=4,5$ の管の箱が閉じた式の点 $(\tfrac12-\mu,\pm\tfrac{\sqrt3}2)$ を含むことを有理数で確かめる（$\tfrac34$ が $y$ の端の二乗の間にあること）。
2. **直線上の 3 点.** 文献の $\mu$ の値 1 点（$M=[\mu,\mu]$）で管の判定をやり直し、位置の箱と文献値を比べる。出典と値は [LITERATURE.json](LITERATURE.json) に記録する。
3. **指数.** $L_{4,5}$ では (0.2) に $u=\tfrac12$、$v=-\tfrac12$、$y=\pm\tfrac{\sqrt3}2$、$r_1=r_2=1$ を入れて

   $$\Omega_{xx}=\tfrac34,\quad\Omega_{yy}=\tfrac94,\quad\Omega_{xy}=\pm\tfrac{3\sqrt3}4(1-2\mu),\qquad\det=\tfrac{27}{16}\bigl(1-(1-2\mu)^2\bigr)=\tfrac{27}4\mu(1-\mu)>0,$$

   跡 $=3>0$ なので極小（指数 0）。軸上の零では $\Omega_{xy}=0$、$\Omega_{xx}=\varphi'>0$、$\Omega_{yy}=G$。(5.2) と $\Omega_x=0$ から $xG=-\mu(1-\mu)D$、$D=|v|^{-3}-|u|^{-3}$。
   - $L_3$：$x<-\mu<0$、$|v|=|u|+1$ から $D<0$、よって $xG>0$、$G<0$。
   - $L_2$：$x>1-\mu>0$、$|u|=|v|+1$ から $D>0$、よって $G<0$。
   - $L_1$：$\varphi(\tfrac12-\mu;\mu)=(\tfrac12-\mu)-4(1-\mu)+4\mu=-\tfrac72(1-2\mu)\le0$ と $\varphi'>0$ から $x_1\ge\tfrac12-\mu\ge0$。$\mu<\tfrac12$ なら $x_1>\tfrac12-\mu>0$ で $|v|<|u|$、$D>0$、$G<0$。$\mu=\tfrac12$ なら $x_1=0$、$G=1-4-4=-7$。

   よって $L_1,L_2,L_3$ は鞍点（指数 1）。$\Omega$ は二天体と無限遠で $+\infty$ になるので、指数の交代和は二点を除いた平面の Euler 標数に等しいはずで、$2-3=-1$ と合う。実行器は文献の $\mu$ で、位置の箱の上の (0.2) の区間から同じ符号を数値でも読む。
