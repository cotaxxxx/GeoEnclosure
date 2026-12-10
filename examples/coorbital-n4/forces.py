"""Pair accumulation by the producer; rowwise assembly by the reader."""
from interval import CFG,GAP,S,ZERO,add,sub,exact,times,chord
from geometry import affine,delta


def values(ch,X,toy,read=False,jac=False):
    n=ch.n
    F=[ZERO]*len(ch.pos)
    J=[[ZERO]*n for _ in F] if jac else None
    if toy:
        for i,g in enumerate(ch.gaps):
            f=delta(g,ch.gaps[i-1])
            F[i]=affine(f,X)
            if jac:
                J[i]=[exact(k*S) for k in f[1]]
        return F,J
    digits=CFG["precision"][int(read)]

    def term(i,j,form):
        lo,hi=affine(form,X)
        k=j-i
        lo=max(k*GAP,lo)
        hi=min(S-(len(ch.pos)-k)*GAP,hi)
        if hi<lo:
            # Necessary separation for a non-adjacent pair implies an empty feasible slice.
            raise EmptySlice
        return chord(lo,hi,digits)

    if read:
        # Assemble every satellite balance independently, in reverse neighbour order.
        for i in range(len(ch.pos)):
            for j in reversed(range(len(ch.pos))):
                if i==j:
                    continue
                l,r=sorted((i,j))
                form=delta(ch.pos[r],ch.pos[l])
                f,h=term(l,r,form)
                sign=1 if i<j else -1
                F[i]=add(F[i],times(sign,f))
                if jac:
                    for k,a in enumerate(form[1]):
                        J[i][k]=add(J[i][k],times(sign*a,h))
    else:
        for i,j,form in ch.pairs:
            f,h=term(i,j,form)
            F[i]=add(F[i],f)
            F[j]=sub(F[j],f)
            if jac:
                for k,a in enumerate(form[1]):
                    t=times(a,h)
                    J[i][k]=add(J[i][k],t)
                    J[j][k]=sub(J[j][k],t)
    return F,J


class EmptySlice(Exception):
    pass
