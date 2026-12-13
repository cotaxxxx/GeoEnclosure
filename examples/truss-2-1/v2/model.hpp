#pragma once
#include "interval.hpp"
#include <string_view>
namespace truss {
inline I natural(){return root(rat(26,25));}
struct Rod { I u,w,r; };
inline Rod rod(Box p,int center){
    I u=p.x-center;
    return {u,p.y,norm(u,p.y)};
}
// A signed direction cosine on a rectangle avoiding its origin.
inline I cosine(I u,I w){
    I b=absI(w);
    auto at=[](double a,double t){return I(a)/norm(a,t);};
    return {at(u.l,u.l<0?b.l:b.h).l,at(u.h,u.h<0?b.h:b.l).h};
}
inline I diagonal(I u,I w){
    I x=absI(u),y=absI(w);
    auto at=[](double a,double b){
        I r=norm(a,b);return sq(a)/(sq(r)*r);
    };
    I h=hull(at(x.l,y.h),at(x.h,y.h));
    h=hull(h,hull(at(x.l,y.l),at(x.h,y.l)));
    if(y.l>0 && !x.misses(root(2)*y.l)) h=hull(h,2/(3*root(3)*y.l));
    return pos(h);
}
inline I mixed(I u,I w){
    auto at=[](double a,double b){
        I r=norm(a,b);return I(a)*b/(sq(r)*r);
    };
    I h=hull(hull(at(u.l,w.l),at(u.l,w.h)),hull(at(u.h,w.l),at(u.h,w.h)));
    auto edge=[&](double d,I t){
        if(d==0){h=hull(h,0);return;}
        I k=I(std::abs(d))/root(2);
        bool positive=!t.misses(k),negative=!t.misses(-k);
        // A subnormal fixed component can occur on a rounded axis.
        // Its critical values are irrelevant if neither point is on the edge.
        if(!positive&&!negative)return;
        I v=2/(3*root(3)*d);
        if(positive)h=hull(h,v);
        if(negative)h=hull(h,-v);
    };
    edge(u.l,w);edge(u.h,w);edge(w.l,u);edge(w.h,u);
    return h;
}
inline Mat projection(Rod a){
    I h=-mixed(a.u,a.w);
    return {diagonal(a.w,a.u),h,h,diagonal(a.u,a.w)};
}
enum class Side { inside, outside, crossing };
// The only three registered combinations. The enum value is the ledger byte.
enum class Setting : char { naive='n', domain='d', geo='g' };
inline Setting parse_setting(std::string_view name){
    if(name=="naive")return Setting::naive;
    if(name=="domain")return Setting::domain;
    if(name=="geo")return Setting::geo;
    throw std::runtime_error("unknown setting");
}
constexpr bool local_start(Setting s){return s!=Setting::naive;}
constexpr bool geo_force(Setting s){return s==Setting::geo;}
inline std::string ledger_header(bool physical,Setting s){
    return std::string("TR21v2")+(physical?'P':'G')+static_cast<char>(s);
}
struct Truss {
    bool physical,geo;
    Box Q,start;
    I L=natural(),a=4*L/5,b=6*L/5;
    double la=0,lb=0;
    bool hole=false;
    // Explicit Q for formula checks. Only cell() constructs campaign domains.
    Truss(bool phys,bool setting,Box q):physical(phys),geo(setting),Q(q){}
    double bound(int sign) const {
        I distance=norm(Q.x-(2-L)*sign,Q.y);
        return std::max(physical?a.l:0.,(absI(distance-L)/2).l);
    }
    static Truss cell(bool phys,Setting setting,int i,int j){
        require(0<=i&&i<64&&0<=j&&j<64,"cell");
        I mx=phys?rat(3,10):rat(3,2),my=phys?rat(3,400):rat(3,2);
        auto load=[](I m,int k){return hull(m*(2*k-64)/64,m*(2*k+2-64)/64);};
        return from_load(phys,setting,{load(mx,i),load(my,j)},mx,my,i<32);
    }
    // Also exercised with artificial, off-grid load rectangles (no solve).
    static Truss from_load(bool phys,Setting setting,Box q,I mx,I my,bool negative){
        Truss f(phys,geo_force(setting),q);
        f.la=f.bound(-1);f.lb=f.bound(1);f.hole=(f.la<=0||f.lb<=0);
        f.start={sym((mx/2+f.L).h),sym((my/2+f.L).h)};
        if(!local_start(setting))return f;
        I px=pos(negative?-f.Q.x:f.Q.x);
        double lower=std::max(0.,(px/2).l);
        if(phys){
            I X=f.b-1,c=f.L*(sq(f.b)-1)/(sq(f.b)-sq(X));
            require(c.h<1,"initial x");
            f.start={{lower,std::min(X.h,(px/(2*(1-c))).h)},sym(.5)};
        }else{
            f.start={px/2+sym(f.L.h), f.Q.y/2+sym(f.L.h)};
            if(px.l>(2*(f.L-1)).h)f.start.x.l=lower;
        }
        if(negative)f.start.x=-f.start.x;
        return f;
    }
    bool smooth(Box p) const {return rod(p,-1).r.l>0 && rod(p,1).r.l>0;}
    bool far(Box p) const {return rod(p,-1).r.h<la || rod(p,1).r.h<lb;}
    Side side(Box p) const {
        if(!physical)return Side::inside;
        bool inside=true;
        for(int c:{-1,1}){
            I r=rod(p,c).r;
            if(r.h<a.l||r.l>b.h)return Side::outside;
            if(r.l<a.h||r.h>b.l)inside=false;
        }
        return inside?Side::inside:Side::crossing;
    }
    Box value(Box p) const {
        Rod l=rod(p,-1),r=rod(p,1);
        return {2*p.x-L*(l.u/l.r+r.u/r.r),2*p.y-L*(l.w/l.r+r.w/r.r)};
    }
    Box measure(Box p) const {
        Rod l=rod(p,-1),r=rod(p,1);
        if(!geo) return {(l.r-L)*(l.u/l.r)+(r.r-L)*(r.u/r.r),
                          (l.r-L)*(l.w/l.r)+(r.r-L)*(r.w/r.r)};
        I t=(l.r+r.r)/2;
        t=meet(t,{1,t.h});
        I D=l.r*r.r;
        I ex=2*p.x*(1-L*pos(sq(t)-1)/(t*D)),ey=2*p.y*(1-L*t/D);
        I ax=2*p.x-L*(cosine(l.u,l.w)+cosine(r.u,r.w));
        I ay=2*p.y-L*(cosine(l.w,l.u)+cosine(r.w,r.u));
        return {meet(ex,ax),meet(ey,ay)};
    }
    Mat jac(Box p) const {
        Mat l=projection(rod(p,-1)),r=projection(rod(p,1));
        I h=-L*(l.b+r.b);
        return {2-L*(l.a+r.a),h,h,2-L*(l.d+r.d)};
    }
};
} // namespace
