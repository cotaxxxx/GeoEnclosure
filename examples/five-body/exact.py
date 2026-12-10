"""Exact arithmetic and certificate format shared by the two independent parameterizations."""
import hashlib
import json
from fractions import Fraction as Q
from math import isqrt
from pathlib import Path
import subprocess
import sympy as sp

ROOT=Path(__file__).resolve().parent
CFG=json.loads((ROOT/"PLAN_INPUTS.json").read_text())
X=sp.Symbol("X")
ONE=sp.Poly(1,X,domain="QQ")


def poly(a):
    return sp.Poly(a,X,domain="QQ")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


class Unresolved(Exception):
    pass


class Budget(Exception):
    pass


class Meter:
    def __init__(self, cap):
        self.cap=cap
        self.used=0
        self.where=""
    def visit(self, where):
        self.where=where
        if self.used>=self.cap:
            raise Budget(where)
        self.used+=1


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text())


def save(p,obj):
    with Path(p).open("x") as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")


def manifest(name):
    subprocess.run(["sha256sum","--quiet","-c",name],cwd=ROOT,check=True)


def box(a,b=None):
    return (Q(a),Q(a if b is None else b))


def add(a,b):
    return a[0]+b[0],a[1]+b[1]


def neg(a):
    return -a[1],-a[0]


def mul(a,b):
    vals=[x*y for x in a for y in b]
    return min(vals),max(vals)


def inv(a):
    if a[0]<=0<=a[1]:
        raise Unresolved("denominator contains zero")
    return 1/a[1],1/a[0]


def div(a,b):
    return mul(a,inv(b))


def power(a,n):
    if n%2 or a[0]>=0:
        return a[0]**n,a[1]**n
    vals=[x**n for x in a]
    return (0 if a[1]>=0 else min(vals),max(vals))


H=1<<CFG["sqrt_bits"]
S3=box(Q(isqrt(3*H*H),H),Q(isqrt(3*H*H)+1,H))


def wire(a):
    return list(map(str,a))


def unpack(a):
    l,h=map(Q,a)
    require(l<=h,"interval reversed")
    return l,h


def overlap(a,b):
    return a[0]<=b[1] and b[0]<=a[1]


def sign_box(a):
    if a[0]>0:
        return 1
    if a[1]<0:
        return -1
    raise Unresolved("cannot certify strict sign")


def eval_box(p,ab):
    out=box(0)
    for c in p.all_coeffs():
        out=add(mul(out,ab),box(c))
    return out


def compact_branch(v):
    for i,edge in enumerate([box(Q(1,2)),box(Q(3,4)),mul(S3,box(Q(1,2)))]):
        if v[1]<edge[0]:
            return i
        if v[0]<=edge[1]:
            raise Unresolved("candidate intersects chart boundary")
    return 3


def ints(p):
    return [int(c) for c in p.clear_denoms(convert=True)[1].primitive()[1].all_coeffs()]


def value_sign(coeffs,x):
    # Homogeneous Horner evaluation; the denominator is positive.
    a,b=x.numerator,x.denominator
    val=coeffs[0]
    power_b=1
    for c in coeffs[1:]:
        power_b*=b
        val=val*a+c*power_b
    return (val>0)-(val<0)


class Equation:
    def __init__(self,p,q,reverse):
        g=p.gcd(q)
        if g.is_zero:
            raise Unresolved("identically vanishing equation")
        self.left=p.exquo(g)
        self.right=q.exquo(g)
        norm=self.left**2-3*self.right**2
        require(not norm.is_zero,"irrational constant degeneracy")
        common=g.sqf_part()
        candidate=(g*norm).sqf_part()
        u=1-X if reverse else X
        cuts=poly(u*(u-1)*(2*u-1)*(4*u-3)*(4*u*u-3))
        self.common=ints(common.exquo(common.gcd(cuts)))
        self.candidate=candidate.exquo(candidate.gcd(cuts))
        self.coeffs=ints(self.candidate)

    def physical(self,ab):
        if len(self.common)>1:
            l,h=ab
            ls,rs=value_sign(self.common,l),value_sign(self.common,h)
            if l==h and ls==0:
                return True
            if l<h:
                der=[x*(len(self.common)-1-i) for i,x in enumerate(self.common[:-1])]
                ls=ls or value_sign(der,l)
                rs=rs or -value_sign(der,h)
                if ls!=rs:
                    return True
        return sign_box(eval_box(self.left,ab))!=sign_box(eval_box(self.right,ab))

    def certificate(self):
        return {"candidate":self.coeffs,"common":self.common,
                "left":list(map(str,self.left.all_coeffs())),"right":list(map(str,self.right.all_coeffs()))}


def pack_root(native, reverse):
    return (1-native[1],1-native[0]) if reverse else native


def root_decision(eq,native,piece,reverse,level,height):
    v=pack_root(native,reverse)
    if compact_branch(v)!=piece:
        return "other_chart",None
    if not eq.physical(native):
        return "conjugate",None
    root={"piece":piece,"v":wire(v),"location":"axis","orbit":3}
    if level is None:
        beta=height(native,piece)
        sg=sign_box(beta)
        root["beta"]=wire(beta)
        root["height_sign"]=sg
        if sg>0:
            mass=inv(add(box(1),beta))
            if mass[1]-mass[0]>Q(1,1<<CFG["mu_width_bits"]):
                raise Unresolved("critical mass width")
            root["mu"]=wire(mass)
    return "physical",root
