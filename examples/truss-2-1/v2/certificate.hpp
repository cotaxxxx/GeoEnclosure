#pragma once
#include <type_traits>
#include "local.hpp"
#include <vector>

namespace truss {
inline constexpr unsigned expand_limit=10;
struct Cert {
    Pt z{},d{};
    unsigned growth=0,frame=0;
    Box B,U,K,cart;
    Side kind=Side::crossing;
    double q=0,qU=0;
    bool faces=false;
    unsigned descriptor() const{return (frame<<4)|growth;}
};
struct Center { Mat C; Box R; };
template<class Model> bool center(const Model& f,Pt z,Center& t) {
    Box p=point(z);
    if(!f.smooth(p)||!inverse(f.jac(p),t.C))return false;
    t.R=t.C*(f.Q-f.value(p));
    return true;
}
template<class Model> bool emptyK(const Model& f,Box x) {
    Pt z=x.mid(); Center t;
    if(!center(f,z,t))return false;
    Box k=point(z)+t.R+error(t.C,f.jac(x))*(x-point(z));
    return k.misses(x);
}
inline bool regular(Mat m){return !(m.a*m.d-m.b*m.c).zero();}
inline I component(Box b,bool second){return second?b.y:b.x;}
// Strict preconditioned residual sign on one face, for every P in Q.
// Tangential differentiation only. Monotonicity tightens the bound at endpoints.
template<class Model> bool face_sign(const Model& f,Box b,Mat m,bool second,bool upper){
    I& fixed=second?b.y:b.x;
    fixed=I(upper?fixed.h:fixed.l);
    I free=component(b,!second);
    Mat a=f.jac(b);
    I tangent=second?m.c*a.a+m.d*a.c:m.a*a.b+m.b*a.d;
    auto at=[&](double z){
        Box p=b;
        (second?p.x:p.y)=I(z);
        return component(m*(f.value(p)-f.Q),second);
    };
    I v=at(free.mid())+tangent*(free-I(free.mid()));
    if(!tangent.zero())v=meet(v,hull(at(free.l),at(free.h)));
    return upper?v.l>0:v.h<0;
}
enum class Verdict { reject, enlarge, accept };
template<class Model> Verdict attempt(const Model& f,Pt z,Pt d,const Center& t,
                                    const std::vector<Cert>& old,Cert& out,bool& ax,bool& ay){
    if(!(d.x>0&&d.y>0&&std::isfinite(d.x)&&std::isfinite(d.y)))return Verdict::reject;
    Box b=around(z,d);
    if(!f.smooth(b)||!regular(t.C))return Verdict::reject;
    Side kind=f.side(b);
    if(kind==Side::crossing)return Verdict::reject;
    Box cart=world(f,b);
    for(const Cert& v:old)if(!cart.misses(v.cart))return Verdict::reject;
    Mat j=f.jac(b),e=error(t.C,j);
    double q=contraction(e,d);
    if(!(q<1)&&!regular(j))return Verdict::reject;
    Box k=point(z)+t.R+e*(b-point(z));
    bool faces=!(q<1&&k.strict(b));
    if(faces){
        ax=!face_sign(f,b,t.C,false,false)||!face_sign(f,b,t.C,false,true);
        ay=!face_sign(f,b,t.C,true,false)||!face_sign(f,b,t.C,true,true);
        if(ax||ay)return Verdict::enlarge;
    }
    out={z,d,0,frame_id(f),b,b,k,cart,kind,q,q,faces};
    Pt r=d;
    for(unsigned i=1;i<=expand_limit;++i){
        r={1.5*r.x,1.5*r.y};
        Box u=around(z,r);
        if(!f.smooth(u))break;
        Mat ju=f.jac(u);
        double qu=contraction(error(t.C,ju),d);
        if(!(qu<1)&&!regular(ju))break;
        out.U=u;out.qU=qu;out.growth=i;
    }
    return Verdict::accept;
}
template<class Model> bool at_seed(const Model& f,Pt z,const std::vector<Cert>& old,Cert& out){
    Center t;
    if(!center(f,z,t))return false;
    Pt d{std::max(t.R.x.mag(),0x1p-38)*1.0625,std::max(t.R.y.mag(),0x1p-38)*1.0625};
    for(unsigned i=0;i<=12;++i){
        bool ax=false,ay=false;
        auto v=attempt(f,z,d,t,old,out,ax,ay);
        if(v!=Verdict::enlarge)return v==Verdict::accept;
        if(ax)d.x*=1.25;
        if(ay)d.y*=1.25;
    }
    return false;
}
template<class Model> bool covers(const Model& f,Box x,const Cert& c){
    return c.frame?polar_covers(f,x,c.frame,c.U):x.in(c.U);
}
template<class Model> bool known(const Model& f,Box x,const std::vector<Cert>& certs){
    for(const Cert& v:certs)if(covers(f,x,v))return true;
    return false;
}
inline bool guarded(Pt p,bool local){
    return std::isfinite(p.x)&&std::isfinite(p.y)&&std::abs(p.x)<=(local?1.:4.)
           &&std::abs(p.y)<=(local?.875:4.);
}
// A local frame must be selected by the current leaf. No trust in the encoded frame.
template<class Model> bool restore(const Model& f,Box x,Pt z,unsigned frame,
                                  const std::vector<Cert>& old,Cert& out){
    if(!guarded(z,frame!=0))return false;
    if(!frame)return at_seed(f,z,old,out);
    if constexpr(std::is_same_v<Model,Truss>){
        if(frame!=frame_for(f,x))return false;
        return at_seed(Local(f,frame),z,old,out);
    }
    return false;
}
} // namespace
