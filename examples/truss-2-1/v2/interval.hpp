#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <string>
#include <cfenv>
#include <numeric>

namespace truss {
inline void require(bool ok, const std::string& why) {
    if (!ok) throw std::runtime_error(why);
}
inline void environment(){
    static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);
#ifdef __FAST_MATH__
#error fast-math is not supported
#endif
    volatile double tiny=std::numeric_limits<double>::min();
    volatile double sub=tiny/2;
    require(std::fegetround()==FE_TONEAREST && sub>0 && sub*2==tiny, "rounding or subnormals");
}
inline double up(double x){ return std::nextafter(x, INFINITY); }
inline double down(double x){ return std::nextafter(x, -INFINITY); }
struct I {
    double l,h;
    I(double x=0):I(x,x){}
    I(double a,double b):l(a),h(b) {
        if(!(std::isfinite(l)&&std::isfinite(h)&&l<=h)) throw std::runtime_error("invalid interval");
    }
    double mid() const {return std::midpoint(l,h);}
    double mag() const {return std::max(std::abs(l),std::abs(h));}
    double wid() const {return h-l;}
    bool zero() const {return l<=0 && h>=0;}
    bool in(I b) const {return b.l<=l && h<=b.h;}
    bool strict(I b) const {return b.l<l && h<b.h;}
    bool misses(I b) const {return h<b.l || b.h<l;}
};
inline I operator+(I a,I b){return {down(a.l+b.l),up(a.h+b.h)};}
inline I operator-(I a){return {-a.h,-a.l};}
inline I operator-(I a,I b){return a+(-b);}
inline I operator*(I a,I b){
    const auto mm=std::minmax({a.l*b.l,a.l*b.h,a.h*b.l,a.h*b.h});
    return {down(mm.first),up(mm.second)};
}
inline I operator/(I a,I b){
    if(b.zero()) throw std::runtime_error("division at zero");
    const auto mm=std::minmax({a.l/b.l,a.l/b.h,a.h/b.l,a.h/b.h});
    return {down(mm.first),up(mm.second)};
}
inline I rat(int a,int b){return I(a)/I(b);}
inline I hull(I a,I b){return {std::min(a.l,b.l),std::max(a.h,b.h)};}
inline I meet(I a,I b){return {std::max(a.l,b.l),std::min(a.h,b.h)};}
inline I pos(I a){return {std::max(0.,a.l),a.h};}
inline I absI(I a){return a.zero()?I(0,a.mag()):(a.l>0?a:-a);}
inline I sq(I a){I b=absI(a);return pos(b*b);}
inline I root(I a){
    if (a.l<0) throw std::runtime_error("negative radicand");
    return {std::max(0.,down(std::sqrt(a.l))),up(std::sqrt(a.h))};
}
inline I norm(I a,I b){return root(pos(sq(a)+sq(b)));}
inline I sym(double r){return {-r,r};}
struct Pt { double x,y; };
struct Box {
    I x,y;
    Pt mid() const {return {x.mid(),y.mid()};}
    bool in(Box b) const {return x.in(b.x)&&y.in(b.y);}
    bool strict(Box b) const {return x.strict(b.x)&&y.strict(b.y);}
    bool misses(Box b) const {return x.misses(b.x)||y.misses(b.y);}
    double width() const {return std::max(x.wid(),y.wid());}
};
inline Box point(Pt z){return {I(z.x),I(z.y)};}
inline Box around(Pt z,Pt d){return {I(z.x)+sym(d.x),I(z.y)+sym(d.y)};}
inline Box operator+(Box a,Box b){return {a.x+b.x,a.y+b.y};}
inline Box operator-(Box a,Box b){return {a.x-b.x,a.y-b.y};}
inline bool split(Box a,Box &lo,Box &hi){
    lo=hi=a;
    bool x=a.x.wid()>=a.y.wid();
    I t=x?a.x:a.y;
    double m=t.mid();
    if(!(t.l<m&&m<t.h))return false;
    (x?lo.x:lo.y).h=m;
    (x?hi.x:hi.y).l=m;
    return true;
}
struct Mat {I a,b,c,d;};
inline Box operator*(Mat m,Box x){
    return {m.a*x.x+m.b*x.y,m.c*x.x+m.d*x.y};
}
inline Mat error(Mat c,Mat j){
    return {1-(c.a*j.a+c.b*j.c),-(c.a*j.b+c.b*j.d),
            -(c.c*j.a+c.d*j.c),1-(c.c*j.b+c.d*j.d)};
}
inline bool inverse(Mat j,Mat& m){
    double a=j.a.mid(),b=j.b.mid(),c=j.c.mid(),d=j.d.mid(),det=a*d-b*c;
    if(!std::isfinite(det)||det==0)return false;
    double p=d/det,q=-b/det,r=-c/det,s=a/det;
    if(!std::isfinite(p)||!std::isfinite(q)||!std::isfinite(r)||!std::isfinite(s))return false;
    m={p,q,r,s};return true;
}
inline double contraction(Mat e,Pt d){
    I x=(I(e.a.mag())*d.x+I(e.b.mag())*d.y)/d.x;
    I y=(I(e.c.mag())*d.x+I(e.d.mag())*d.y)/d.y;
    return std::max(x.h,y.h);
}
} // namespace
