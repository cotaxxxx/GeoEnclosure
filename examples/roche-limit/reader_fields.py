"""Replay: derivatives of (h-c)J-I along a direction; no producer jets."""
from arithmetic import V,K,iv
import reader_moments
def evaluate(x,h,full=True):
    d=3+x;k=x*(1-x)/d;y=(x+k*h).clip(V(x.l,K))
    rows,stats=reader_moments.evaluate(x,y,full)
    i,j=rows[0][0],rows[1][0];r=i/j
    if not full:return r,stats
    def derivatives(row,b):
        _,a,c,e,f,g=row
        return -3*a/2,-b*c,15*e/4,3*b*f/2,b*(b+1)*g
    ai,aj=[derivatives(row,iv(1+2*m)/2) for m,row in enumerate(rows)]
    kp=-1+12/(d*d);kpp=-24/(d*d*d);yp0=1+kp*h
    def first(a,yp):return a[0]+a[1]*yp
    den=j+k*(r*aj[1]-ai[1]);den=V(max(den.l,j.l//2),den.u)
    v=(first(ai,yp0)-r*first(aj,yp0))/den;yp=yp0+k*v;ypp=kpp*h+2*kp*v
    def second(a,acc):return a[2]+2*a[3]*yp+a[4]*yp*yp+a[1]*acc
    w=(second(ai,ypp)-r*second(aj,ypp)-2*v*first(aj,yp))/den;ypp=ypp+k*w
    s=(x*y).root(2);sp=(y+x*yp)/(2*s);spp=(2*yp+x*ypp-2*sp*sp)/(2*s)
    q=(1-x)/d;qp=-4/(d*d);qpp=8/(d*d*d);ip=first(ai,yp)
    h1=2*(sp*q+s*qp);h2=2*(spp*q+2*sp*qp+s*qpp)
    return {"h-R":h-r,"mu":2*s*q*i,"tangent":h1*i+2*s*q*ip,
            "curvature":h2*i+2*h1*ip+2*s*q*second(ai,ypp),"y":y},stats
