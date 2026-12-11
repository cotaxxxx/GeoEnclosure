"""Enclosures for proof and a separate numerical seed from the current box."""
import numpy as np
from fractions import Fraction
from interval import CFG,S,exact,add,sub,mul
from geometry import affine,contained,midpoint,physical,lift,subset
from forces import EmptySlice,values


def kraw(ch,X,toy,read):
    m=midpoint(X)
    if not toy and not physical(m,ch,whole=True):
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


def witness(label,center,bits,toy,read,ch):
    radius=S>>bits
    X=tuple((x-radius,x+radius) for x in center)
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


def width(X):
    return max(h-l for l,h in X)


POLISH=int(Fraction(CFG['polish_at'])*S)
DISCOVER=int(Fraction(CFG['discovery_width'])*S)


def classify(ch,X,toy,read,certs):
    """Returns a leaf label or the remaining enclosure of all admissible roots."""
    if not physical(X,ch): return 'OUT',X
    try:
        F,_=values(ch,X,toy,read)
        if any(l>0 or h<0 for l,h in F): return 'NO',X
        label=contained(ch,X,certs)
        if label or (not toy and width(X)>POLISH): return label,X
        for _ in range(CFG['polish_steps']):
            data=kraw(ch,X,toy,read)
            if data is None: break
            Y=tuple((max(a,l),min(b,h)) for (a,b),(l,h) in zip(X,data[0]))
            if any(a>b for a,b in Y) or not physical(Y,ch): return 'NO',Y
            label=contained(ch,Y,certs)
            if label: return label,Y
            if Y==X: break
            X=Y
    except EmptySlice:
        return 'OUT',X
    return None,X


def eligible(ch,X):
    return width(X)<=DISCOVER and physical(midpoint(X),ch,True)


def near(center,X):
    pad=CFG['newton_margin_ticks']
    return len(center)==len(X) and all(type(p) is int and a-pad<=p<=b+pad
                                       for p,(a,b) in zip(center,X))


def newton(ch,X,toy):
    """Only a hint. No outcome here can discard a box or increment a count."""
    p=midpoint(X)
    updates=0
    for _ in range(CFG['newton_max']):
        f,j=values(ch,p,toy,False,True)
        a=np.array([[(l+h)/(2*S) for l,h in j[i]] for i in ch.rows])
        b=np.array([sum(f[i])/(2*S) for i in ch.rows])
        try:
            step=np.linalg.solve(a,b)
        except np.linalg.LinAlgError:
            return None,updates,'singular'
        if not np.isfinite(step).all() or np.max(np.abs(step))>2:
            return None,updates,'invalid or outside'
        dx=[round(float(d)*S) for d in step]
        p=tuple(exact(x[0]-d) for x,d in zip(p,dx))
        updates+=1
        if not physical(p,ch,True): return None,updates,'outside'
        if max(map(abs,dx))<=CFG['newton_stop_ticks']: break
    center=[x[0] for x in p]
    if not near(center,X): return None,updates,'distant'
    return center,updates,'try'


def relation(A,W,certs):
    """Whole-box inclusion identifies a duplicate; disjoint K images prove novelty."""
    images=[tuple(affine(f,W['K']) for f in alias) for alias in A.aliases]
    same=[]
    for key,old in certs.items():
        if any(subset(Y,old['X']) for Y in images):
            same.append(key)
        elif not all(any(h<l0 or h0<l for (l,h),(l0,h0) in zip(Y,old['K']))
                     for Y in images):
            return None
    if len(same)>1: raise ArithmeticError('multiple incompatible classes')
    return ('same',same[0]) if same else ('new','C'+str(len(certs)+1))


def trials(ch,A,center,toy,read,certs,charge,log):
    """Rebuild each attempt in either path; charge before evaluating a witness."""
    base=[x[0] for x in lift(ch,tuple(map(exact,center)))]
    for bits in CFG['radius_bits']:
        charge()
        w=witness('A',base,bits,toy,read,A)
        log.append({'chart':'A','bits':bits,'proof':w})
        if w is None: continue
        if ch.name!='A':
            small=bits+CFG['chart_radius_extra']
            charge()
            local=witness(ch.name,center,small,toy,read,ch)
            log.append({'chart':ch.name,'bits':small,'proof':local})
            if not local or not subset(lift(ch,local['K']),w['X']): continue
        match=relation(A,w,certs)
        if match:
            status,label=match
            if status=='new': certs[label]=w
            return [status,label]
    return None
