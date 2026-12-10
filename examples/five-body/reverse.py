"""Reciprocal coordinate, denominator-cleared forces and independent Descartes bisection."""
from fractions import Fraction as Q
from functools import lru_cache
from math import comb
from exact import (CFG,S3,X,Equation,Unresolved,add,box,div,mul,neg,poly,power,
                   compact_branch,eval_box,inv,sign_box,value_sign,wire)


@lru_cache(maxsize=4)
def profile(piece):
    n=poly(1-4*X)
    d=poly(4*X*(1-X))
    h=poly(4*X**2-2*X+1)
    sign_center=-1 if piece in (0,1) else 1
    sign_vertex=1 if piece==3 else -1
    v=(n-d)**2
    p=3*d**3*n**2*(sign_vertex*h**3+(2*n+d)*v)
    q=-n**3*v*h**3
    den=3*v*h**3*(n**3-sign_center*d**3)
    g=p.gcd(q).gcd(den)
    return p.exquo(g),q.exquo(g),den.exquo(g)


def equation(piece,level):
    p,q,den=profile(piece)
    if level is None:
        div_prime=den.diff()
        return Equation(p.diff()*den-p*div_prime,q.diff()*den-q*div_prime,True)
    return Equation(p-den.mul_ground(level),q,True)


def height(w,piece):
    # Use the multiplied-by-t^2 equation, independently of expanded coefficients.
    d=mul(box(4),mul(w,add(box(1),neg(w))))
    t=div(add(box(1),mul(box(-4),w)),d)
    h=div(add(box(1),mul(w,add(mul(box(4),w),box(-2)))),d)
    sigma=-1 if piece<2 else 1
    eps=1 if piece==3 else -1
    direct=div(box(eps),power(add(t,box(-1)),2))
    pair=div(add(box(1),mul(box(2),t)),power(h,3))
    force=add(add(direct,pair),neg(mul(t,div(S3,box(3)))))
    return div(mul(power(t,2),force),add(power(t,3),box(-sigma)))


def bernstein(coeff):
    n=len(coeff)-1
    asc=coeff[::-1]
    return [sum(asc[j]*comb(n-j,i-j) for j in range(i+1)) for i in range(n+1)]


def split(b):
    # b is in the binomially weighted Bernstein convention: coefficients of
    # (1+x)^n p(x/(1+x)). Use homogeneous substitutions for the two halves.
    n=len(b)-1
    left=[sum(b[j]*comb(n-j,i-j) for j in range(i+1)) << (n-i) for i in range(n+1)]
    right=[sum(b[j]*comb(j,i) for j in range(i,n+1)) << i for i in range(n+1)]
    return left,right


def variation(b):
    signs=[x>0 for x in b if x]
    return sum(x!=y for x,y in zip(signs,signs[1:]))


def reader_candidate(eq,native,piece,level,height_fun):
    l,h=native
    v=1-h,1-l
    if compact_branch(v)!=piece:
        return "other_chart",None
    # The interval contains exactly one candidate. Count a common zero on the
    # open isolating interval (rational singleton and boundary zeros separately).
    g=eq.common
    common=False
    if len(g)>1:
        if l==h:
            common=value_sign(g,l)==0
        else:
            side=[value_sign(g,x) for x in (l,h)]
            if 0 in side:
                derivative=[a*(len(g)-1-i) for i,a in enumerate(g[:-1])]
                side=[side[0] or value_sign(derivative,l),side[1] or -value_sign(derivative,h)]
            common=side[0]*side[1]<0
    if not common:
        left=eval_box(eq.left,native)
        radical=mul(S3,eval_box(eq.right,native))
        plus=add(left,radical)
        if plus[0]>0 or plus[1]<0:
            return "conjugate",None
        minus=add(left,neg(radical))
        if minus[0]<=0<=minus[1]:
            raise Unresolved("cannot separate signed radical equations")
    row={"piece":piece,"v":wire(v),"location":"axis","orbit":3}
    if level is None:
        beta=height_fun(native,piece)
        row.update(beta=wire(beta),height_sign=sign_box(beta))
        if row["height_sign"]>0:
            mu=inv(add(box(1),beta))
            if mu[1]-mu[0]>Q(1,1<<CFG["mu_width_bits"]):
                raise Unresolved("critical mass width")
            row["mu"]=wire(mu)
    return "physical",row


def solve_chart(eq,piece,level,meter,emit,height_fun=height,max_depth=None):
    cap=CFG["reader_depth"] if max_depth is None else max_depth
    emit({"kind":"equation","piece":piece,**eq.certificate()})
    found=[]
    def take(l,h):
        tag,root=reader_candidate(eq,(l,h),piece,level,height_fun)
        emit({"kind":"candidate","piece":piece,"native":wire((l,h)),"tag":tag,"root":root})
        if root is not None:
            found.append(root)
    pending=[(Q(0),Q(1),0,bernstein(eq.coeffs))]
    while pending:
        l,h,depth,b=pending.pop()
        meter.visit(f"reader J{piece} depth {depth}")
        n=variation(b)
        emit({"kind":"descartes","piece":piece,"w":wire((l,h)),"variations":n})
        if n==0:
            continue
        if n==1:
            # The first nonzero coefficient gives the sign just inside the left endpoint.
            left_sign=next(1 if x>0 else -1 for x in b if x)
            while True:
                if depth>=CFG["reader_bits"]:
                    try:
                        take(l,h)
                        break
                    except Unresolved:
                        pass
                if depth>=cap:
                    raise Unresolved(f"unresolved singleton J{piece} at {l},{h}")
                meter.visit(f"reader refine J{piece} depth {depth}")
                mid=(l+h)/2
                sign=value_sign(eq.coeffs,mid)
                if not sign:
                    take(mid,mid)
                    break
                if sign==left_sign:
                    l=mid
                else:
                    h=mid
                depth+=1
            continue
        if depth>=cap:
            raise Unresolved(f"multiple candidate box J{piece} at {l},{h}")
        mid=(l+h)/2
        left,right=split(b)
        if value_sign(eq.coeffs,mid)==0:
            take(mid,mid)
        pending.extend([(mid,h,depth+1,right),(l,mid,depth+1,left)])
    return sorted(found,key=lambda r:Q(r["v"][0]))
