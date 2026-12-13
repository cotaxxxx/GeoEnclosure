#pragma once
#include "model.hpp"
namespace truss {
// 0 is Cartesian. 1..4 around A and 5..8 around B, with e=+x,+y,-x,-y.
inline int support(unsigned code){return code<=4?-1:1;}
inline Box rotate(Box v,unsigned k){
    switch(k%4){
        case 0:return v;
        case 1:return {-v.y,v.x};
        case 2:return {-v.x,-v.y};
        default:return {v.y,-v.x};
    }
}
inline Box scaled(I s,Box v){return {s*v.x,s*v.y};}
inline I cross(Box a,Box b){return a.x*b.y-a.y*b.x;}
inline Box direction(unsigned code,I t){
    // Monotone in |t| for the first component, in t for the second.
    auto first=[](double a){return (1-sq(a))/(1+sq(a));};
    auto second=[](double a){return 2*I(a)/(1+sq(a));};
    I v=absI(t);
    return rotate({hull(first(v.l),first(v.h)),hull(second(t.l),second(t.h))},code-1);
}
template<class F> unsigned frame_for(const F&,Box){return 0;}
inline unsigned frame_for(const Truss& f,Box x){
    if(f.physical)return 0;
    Pt p=x.mid();
    int c=p.x<0?-1:1;
    if(rod(point(p),c).r.h>.75)return 0;
    double dx=p.x-c;
    unsigned k=std::abs(dx)>=std::abs(p.y)?(dx<0?2:0):(p.y<0?3:1);
    return (c<0?1u:5u)+k;
}
// Inverse is used for discovery only. Accepted certificates are verified forward.
inline Pt local_start_point(Box x,unsigned code){
    Pt p=x.mid();
    Box v=rotate({I(p.x)-support(code),I(p.y)},(5-code%4)%4);
    double r=std::hypot(v.x.mid(),v.y.mid());
    return {r,v.y.mid()/(r+v.x.mid())};
}
inline Box other_vector(Box p,int c){return {p.x+c,p.y};}
inline Box unit(Box v){
    I r=norm(v.x,v.y);
    return {v.x/r,v.y/r};
}
inline Box necessary(const Truss& f,Box p,int c){
    // At a zero, N=(L-2r)u. No evaluation of the short rod's unit vector.
    return Box{2*c,0}-scaled(f.L,unit(other_vector(p,c)))-f.Q;
}
template<class F> bool radial_empty(const F&,Box){return false;}
inline bool radial_empty(const Truss& f,Box x){
    if(f.physical)return false;
    int c=x.x.mid()<0?-1:1;
    I r=rod(x,c).r;
    if(r.h>.75)return false;
    Box n=necessary(f,x,c);
    return norm(n.x,n.y).misses(absI(f.L-2*r));
}
struct Local {
    const Truss& f;
    unsigned code;
    int c;
    Box Q;
    Local(const Truss& model,unsigned frame):f(model),code(frame),c(support(frame)),Q(f.Q){
        require(frame>=1 && frame<=8 && !f.physical,"local coordinate");
    }
    bool smooth(Box b) const {return b.x.mag()<=1 && b.y.mag()<=.875;}
    Box xy(Box b) const {return Box{c,0}+scaled(b.x,direction(code,b.y));}
    Side side(Box b) const{
        if(b.x.l>0)return Side::inside;
        // s>=1 on the extended box, L<2*sqrt(2). Negative r cannot
        // yield a load strictly inside the limiting circle.
        if(b.x.h>0 && f.L.h<2 && norm(Q.x-(2-f.L)*c,Q.y).h<f.L.l)return Side::inside;
        return Side::crossing;
    }
    Box value(Box b) const{
        Box u=direction(code,b.y),w=Box{2*c,0}+scaled(b.x,u);
        return Box{2*c,0}+scaled(2*b.x-f.L,u)-scaled(f.L,unit(w));
    }
    Mat jac(Box b) const{
        Box u=direction(code,b.y),w=Box{2*c,0}+scaled(b.x,u);
        Box up=scaled(2/(1+sq(b.y)),rotate(u,1));
        Mat T=projection({w.x,w.y,norm(w.x,w.y)});
        Box dr=scaled(2,u)-scaled(f.L,T*u);
        Box dt=scaled(2*b.x-f.L,up)-scaled(f.L*b.x,T*up);
        return {dr.x,dt.x,dr.y,dt.y};
    }
};
template<class F> Box world(const F&,Box b){return b;}
inline Box world(const Local& f,Box b){return f.xy(b);}
template<class F> unsigned frame_id(const F&){return 0;}
inline unsigned frame_id(const Local& f){return f.code;}
template<class F> bool polar_covers(const F&,Box,unsigned,Box){return false;}
inline bool polar_covers(const Truss& f,Box x,unsigned frame,Box u){
    int c=support(frame);
    I radius=rod(x,c).r;
    double lower=(c<0?f.la:f.lb);
    if(radius.h<lower)return true; // empty by the same clearance used in far()
    radius.l=std::max(radius.l,lower);
    if(!radius.in(u.x))return false;
    auto wedge=[&](Box v){
        return cross(direction(frame,u.y.l),v).l>=0 &&
               cross(v,direction(frame,u.y.h)).l>=0;
    };
    if(wedge({x.x-c,x.y}))return true;
    I sign=f.L-2*radius;
    if(sign.zero())return false;
    // Radius in U implies the other support is at least one unit away.
    Box n=necessary(f,x,c);
    if(sign.h<0)n={-n.x,-n.y};
    return wedge(n);
}
} // namespace
