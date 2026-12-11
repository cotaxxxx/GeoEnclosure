"""Class witnesses and root-preserving box exclusions on the fixed lattice."""
import numpy as np
from interval import CFG,S,ZERO,exact,add,sub,mul
from geometry import CHART,affine,candidates,contained,midpoint,physical
from forces import EmptySlice,values


def kraw(ch,X,toy,read):
    m=midpoint(X)
    if not physical(m,ch,whole=True):
        return None
    f,j0=values(ch,m,toy,read,True)
    _,jb=values(ch,X,toy,read,True)
    j=[[j0[i][k] for k in range(ch.n)] for i in ch.rows]
    try:
        C=np.linalg.inv(np.array([[(a+b)/(2*S) for a,b in row] for row in j]))
    except np.linalg.LinAlgError:
        return None
    if not np.isfinite(C).all():
        return None
    C=[[exact(round(float(v)*S)) for v in row] for row in C]
    image=[]
    norm=0
    for i,c in enumerate(C):
        y=m[i]
        for k,row in enumerate(ch.rows):
            y=sub(y,mul(c[k],f[row]))
        row_norm=0
        for k in range(ch.n):
            e=exact(S if i==k else 0)
            for v,r in zip(c,ch.rows):
                e=sub(e,mul(v,jb[r][k]))
            row_norm+=max(abs(e[0]),abs(e[1]))
            y=add(y,mul(e,sub(X[k],m[k])))
        norm=max(norm,row_norm)
        image.append(y)
    return tuple(image),norm


def witness(label,center,bits,toy,read,ch=None):
    radius=S>>bits
    X=tuple((x-radius,x+radius) for x in center)
    ch=CHART["A"] if ch is None else ch
    if not physical(X,ch,whole=True):
        return None
    data=kraw(ch,X,toy,read)
    if data is None:
        return None
    image,q=data
    if q>=S or any(a>=c or d>=b for (a,b),(c,d) in zip(X,image)):
        return None
    gaps=[affine(g,X) for g in ch.gaps]
    return {"id":label,"X":X,"radius_bits":bits,"K":image,"q":q,
            "max_gap":(max(p[0] for p in gaps),max(p[1] for p in gaps))}


def prepare(toy,read,visit,emit,profile=CFG,ch=None):
    result={}
    for label,center in candidates(toy,profile):
        for bits in CFG["radius_bits"]:
            visit()
            record=witness(label,center,bits,toy,read,ch)
            emit({"kind":"trial","id":label,"radius_bits":bits,"witness":record})
            if record:
                result[label]=record
                break
        else:
            raise Incomplete("unconfirmed representative "+label)
    gaps=sorted(r["max_gap"] for r in result.values())
    if any(left[1]>=right[0] for left,right in zip(gaps,gaps[1:])):
        raise Incomplete("overlapping maximal gaps")
    return result


class Incomplete(Exception):
    pass


def classify(ch,X,toy,read,certs):
    if not physical(X,ch):
        return "OUT"
    try:
        F,_=values(ch,X,toy,read)
        if any(l>0 or h<0 for l,h in F):
            return "NO"
        found=contained(ch,X,certs)
        if found:
            return found
        if max(b-a for a,b in X)>S//32:
            return None
        for step in range(CFG["polish_steps"]):
            data=kraw(ch,X,toy,read)
            if data is None:
                break
            image,_=data
            reduced=tuple((max(a,l),min(b,h)) for (a,b),(l,h) in zip(X,image))
            if any(a>b for a,b in reduced) or not physical(reduced,ch):
                return "NO"
            found=contained(ch,reduced,certs)
            if found:
                return found
            if reduced==X:
                break
            X=reduced
    except EmptySlice:
        return "OUT"
    return None

