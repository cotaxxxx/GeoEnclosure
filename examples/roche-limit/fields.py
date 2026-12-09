"""Producer: second-order bivariate differentiation in coordinates (x,h)."""
from arithmetic import V,K,iv,bounds
import moments
class Jet:
    def __init__(self,a,x=0,h=0,xx=0,xh=0,hh=0):
        self.z=tuple(map(iv,(a,x,h,xx,xh,hh)))
    def __add__(self,b):return Jet(*(a+c for a,c in zip(self.z,jet(b).z)))
    __radd__=__add__
    def __neg__(self):return Jet(*(-a for a in self.z))
    def __sub__(self,b):return self+-jet(b)
    def __rsub__(self,b):return jet(b)+-self
    def __mul__(self,b):
        a,x,h,xx,xh,hh=self.z;b,u,v,uu,uv,vv=jet(b).z
        return Jet(a*b,x*b+a*u,h*b+a*v,xx*b+2*x*u+a*uu,xh*b+x*v+h*u+a*uv,hh*b+2*h*v+a*vv)
    __rmul__=__mul__
    def unary(self,y,p,q):
        _,x,h,xx,xh,hh=self.z
        return Jet(y,p*x,p*h,q*x*x+p*xx,q*x*h+p*xh,q*h*h+p*hh)
    def inv(self):
        f=1/self.z[0];return self.unary(f,-f*f,2*f*f*f)
    def __truediv__(self,b):return self*jet(b).inv()
    def sqrt(self):
        f=self.z[0].root(2);return self.unary(f,1/(2*f),-1/(4*f*f*f))
def jet(v):return v if isinstance(v,Jet) else Jet(v)
def evaluate(x,h,full=True):
    X=Jet(x,1);H=Jet(h,0,1)
    Y=X+X*(1-X)/(3+X)*H
    y=Y.z[0].clip(V(x.l,K))
    rows,stats=moments.evaluate(x,y,full)
    if not full:return rows[0][0]/rows[1][0],stats
    _,p,q,pp,pq,qq=Y.z
    def compose(row,b):
        a,dx,dy,dxx,dxy,dyy=row
        dx=dx*(-iv(3)/2);dy=dy*(-b)
        dxx=dxx*15/4;dxy=dxy*3*b/2;dyy=dyy*b*(b+1)
        return Jet(a,dx+dy*p,dy*q,dxx+2*dxy*p+dyy*p*p+dy*pp,dxy*q+dyy*p*q+dy*pq,dyy*q*q+dy*qq)
    I=compose(rows[0],iv(1)/2);J=compose(rows[1],iv(3)/2)
    R=I/J;U=2*(X*Y).sqrt()*(1-X)*I/(3+X)
    a,rx,rh,rxx,rxh,rhh=R.z;u,ux,uh,uxx,uxh,uhh=U.z
    den=1-rh;den=V(max(den.l,K//2),den.u)
    v=rx/den;w=(rxx+2*rxh*v+rhh*v*v)/den
    return {"h-R":h-a,"mu":u,"tangent":ux+uh*v,"curvature":uxx+2*uxh*v+uhh*v*v+uh*w,"y":y},stats
