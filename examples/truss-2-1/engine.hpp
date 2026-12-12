#pragma once
#include "model.hpp"
#include <bit>
#include <istream>
#include <ostream>
#include <vector>

namespace truss {
inline constexpr unsigned cap=8191,depth_limit=32,expand_limit=6;
inline constexpr double factors[]={1.125,1.5,2.,3.,4.,6.,8.};
struct Cert {
    Pt z{},d{};
    unsigned growth=0;
    Box B,U,K;
    Side kind=Side::crossing;
    double q=0,qU=0;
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
// Prove existence in B for every load, then uniqueness on a possibly larger U.
template<class Model> bool prove(const Model& f,Pt z,Pt d,const Center& t,
                                const std::vector<Cert>& old, Cert& out){
    if(!(d.x>0 && d.y>0 && std::isfinite(d.x) && std::isfinite(d.y)))return false;
    Box b=around(z,d);
    for(const Cert& v:old)if(!b.misses(v.B))return false;
    if(!f.smooth(b))return false;
    Side kind=f.side(b);
    if(kind==Side::crossing)return false;
    Mat c=t.C;
    if((c.a*c.d-c.b*c.c).zero())return false;
    Mat e=error(c,f.jac(b));
    Box k=point(z)+t.R+e*(b-point(z));
    if(!k.strict(b))return false;
    double q=contraction(e,d);
    if(!(q<1))return false;
    out={z,d,0,b,b,k,kind,q,q};
    for(unsigned m=1;m<=expand_limit;++m){
        Box u=around(z,{std::ldexp(d.x,m),std::ldexp(d.y,m)});
        if(!f.smooth(u))break;
        double qU=contraction(error(c,f.jac(u)),d);
        if(!(qU<1))break;
        out.U=u;out.qU=qU;out.growth=m;
    }
    return true;
}
template<class Model> bool at_seed(const Model& f,Pt z,const std::vector<Cert>& old, Cert& out){
    Center t;
    if(!center(f,z,t))return false;
    Pt r{std::max(t.R.x.mag(),0x1p-38),std::max(t.R.y.mag(),0x1p-38)};
    for(double scale:factors)
        if(prove(f,z,{r.x*scale,r.y*scale},t,old,out))return true;
    return false;
}
struct Stats {
    unsigned nodes=0,tries=0,steps=0,peak=0,accepted=0,inside=0;
    unsigned geometric=0,covered=0,direct=0,kraw=0,splits=0;
    char state='C';
    int count() const {return state=='C'?int(inside):-1;}
};
inline Box neighborhood(Box x){
    return {x.x+sym(x.x.wid()),x.y+sym(x.y.wid())};
}
template<class Model> bool propose(const Model& f,Box x,Stats& s,
                                   const std::vector<Cert>& old,Cert& out) {
    Pt z=x.mid(),load=f.Q.mid();
    Box guard=neighborhood(x);
    for(unsigned i=0;i<8;++i){
        Mat c;
        if(!f.smooth(point(z))||!inverse(f.jac(point(z)),c))return false;
        Pt v=f.value(point(z)).mid();
        double a=load.x-v.x,b=load.y-v.y;
        Pt w{z.x+(c.a.l*a+c.b.l*b),z.y+(c.c.l*a+c.d.l*b)};
        ++s.steps;
        if(!std::isfinite(w.x)||!std::isfinite(w.y)||!point(w).in(guard))return false;
        if(w.x==z.x&&w.y==z.y)break;
        z=w;
    }
    return at_seed(f,z,old,out);
}
inline bool known(Box x,const std::vector<Cert>& certs){
    for(const Cert& v:certs)if(x.in(v.U))return true;
    return false;
}
inline bool eligible(Box x,unsigned depth){return depth%2==0&&x.width()<=.25;}
inline void byte(std::ostream& o,unsigned v){
    require(v<=255,"byte");o.put(static_cast<char>(static_cast<unsigned char>(v)));
    if(!o)throw std::runtime_error("ledger write");
}
inline unsigned take(std::istream& i){
    int x=i.get();if(x<0)throw std::runtime_error("truncated ledger");
    return unsigned(x);
}
inline void real(std::ostream& o,double x){
    auto n=std::bit_cast<uint64_t>(x);
    for(unsigned j=0;j<8;++j)byte(o,(n>>(8*j))&255);
}
inline double real(std::istream& i){
    uint64_t n=0;
    for(unsigned j=0;j<8;++j)n|=uint64_t(take(i))<<(8*j);
    double x=std::bit_cast<double>(n);require(std::isfinite(x),"bad witness");return x;
}
inline void write_node(std::ostream& stream,char tag,const Cert* c=nullptr){
    byte(stream,unsigned(tag)+(c?128:0));
    if(c){
        for(double v:{c->z.x,c->z.y,c->d.x,c->d.y})real(stream,v);
        byte(stream,c->growth);byte(stream,c->kind==Side::inside?1:0);
    }
}
inline void add(std::vector<Cert>& list,Stats& s,const Cert& c){
    list.push_back(c);++s.accepted;
    if(c.kind==Side::inside)++s.inside;
}
struct Task {Box x;unsigned depth;};
struct Limit {unsigned nodes=cap,depth=depth_limit;};
template<class Model> Stats solve(const Model& f,std::ostream& stream,Limit lim={}){
    Stats s;
    std::vector<Cert> list;
    std::vector<Task> stack{{f.start,0}};
    while(!stack.empty()){
        if(s.nodes==lim.nodes){s.state='N';break;}
        auto [x,h]=stack.back();stack.pop_back();++s.nodes;s.peak=std::max(h,s.peak);
        if(f.hole){write_node(stream,'H');s.state='H';break;}
        if(f.far(x)||f.side(x)==Side::outside){write_node(stream,'G');++s.geometric;continue;}
        if(known(x,list)){write_node(stream,'U');++s.covered;continue;}
        bool smooth=f.smooth(x);
        Cert c;bool got=false;
        if(smooth){
            if(f.measure(x).misses(f.Q)){write_node(stream,'F');++s.direct;continue;}
            if(emptyK(f,x)){write_node(stream,'K');++s.kraw;continue;}
            if(eligible(x,h)){
                ++s.tries;
                got=propose(f,x,s,list,c);
                if(got)add(list,s,c);
            }
        }
        const Cert* w=got?&c:nullptr;
        if(got&&x.in(c.U)){write_node(stream,'U',w);++s.covered;continue;}
        Box lo,hi;
        if(h==lim.depth){
            s.state=!smooth?'S':(f.side(x)==Side::crossing?'L':'D');
            write_node(stream,s.state,w);break;
        }
        if(!split(x,lo,hi)){s.state='Z';write_node(stream,'Z',w);break;}
        write_node(stream,'B',w);++s.splits;
        stack.push_back({hi,h+1});stack.push_back({lo,h+1});
    }
    byte(stream,'!');byte(stream,s.state);return s;
}
} // namespace
