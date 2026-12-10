"""Increasing hyperbola chart, rational-function differentiation and continued-fraction isolation."""
from fractions import Fraction as Q
from functools import lru_cache
import sympy as sp
from sympy.polys.fields import field
from exact import (CFG,S3,Equation,Unresolved,add,box,div,inv,mul,neg,poly,power,
                   root_decision,value_sign,wire)

SIGNS=((-1,-1),(-1,-1),(1,-1),(1,1))


@lru_cache(maxsize=4)
def profile(piece):
    _,v=field("X",sp.QQ)
    t=(4*v-3)/(4*v*(1-v))
    q=(4*v*v-6*v+3)/(4*v*(1-v))
    s,e=SIGNS[piece]
    a=e/(t-1)**2+(2*t+1)/q**3
    d=t-s/t**2
    return v,a/d,-t/(3*d)


def equation(piece,level):
    v,u,b=profile(piece)
    if level is None:
        u,b=u.diff(v),b.diff(v)
    else:
        u=u-sp.QQ(level.numerator,level.denominator)
    return Equation(poly((u.numer*b.denom).as_expr()),poly((b.numer*u.denom).as_expr()),False)


def height(v,piece):
    d=mul(box(4),mul(v,add(box(1),neg(v))))
    t=div(add(mul(box(4),v),box(-3)),d)
    q=div(add(add(mul(box(4),power(v,2)),mul(box(-6),v)),box(3)),d)
    s,e=SIGNS[piece]
    a=add(div(box(e),power(add(t,box(-1)),2)),div(add(mul(box(2),t),box(1)),power(q,3)))
    return div(add(a,neg(div(t,S3))),add(t,neg(div(box(s),power(t,2)))))


def solve_chart(eq,piece,level,meter,emit,height_fun=height):
    width=Q(1,1<<CFG["solver_bits"])
    meter.visit(f"solver isolation J{piece}")
    emit({"kind":"equation","piece":piece,**eq.certificate()})
    roots=[]
    for (a,b),mult in eq.candidate.intervals(eps=sp.Rational(width),inf=0,sup=1):
        l,h=Q(a),Q(b)
        for step in range(CFG["solver_depth"]+1):
            meter.visit(f"solver J{piece} candidate {l}")
            try:
                tag,root=root_decision(eq,(l,h),piece,False,level,height_fun)
                break
            except Unresolved:
                if step==CFG["solver_depth"] or l==h:
                    raise
                mid=(l+h)/2
                sm=value_sign(eq.coeffs,mid)
                if sm==0:
                    l=h=mid
                elif sm==value_sign(eq.coeffs,l):
                    l=mid
                else:
                    h=mid
        emit({"kind":"candidate","piece":piece,"native":wire((l,h)),"tag":tag,"root":root})
        if root is not None:
            roots.append(root)
    return roots
