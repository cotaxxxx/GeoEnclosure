#pragma once
#include "certificate.hpp"
#include <bit>
#include <istream>
#include <ostream>
#include <vector>

namespace truss {
inline constexpr unsigned cap=8191,depth_limit=32;
struct Stats {
    unsigned nodes=0,tries=0,steps=0,peak=0,accepted=0,inside=0;
    unsigned polar=0,faces=0;
    unsigned geometric=0,covered=0,direct=0,kraw=0,splits=0;
    char state='C';
    int count() const {return state=='C'?int(inside):-1;}
};
template<class Model> bool newton(const Model& f,Pt z,Stats& s,
                                    const std::vector<Cert>& old,Cert& out){
    Pt load=f.Q.mid();
    bool local=frame_id(f)!=0;
    if(!guarded(z,local))return false;
    for(unsigned i=0;i<8;++i){
        Mat c;
        if(!f.smooth(point(z))||!inverse(f.jac(point(z)),c))return false;
        Pt v=f.value(point(z)).mid();
        double a=load.x-v.x,b=load.y-v.y;
        Pt w{z.x+(c.a.l*a+c.b.l*b),z.y+(c.c.l*a+c.d.l*b)};
        ++s.steps;
        if(!guarded(w,local))return false;
        if(w.x==z.x&&w.y==z.y)break;
        z=w;
    }
    return at_seed(f,z,old,out);
}
template<class Model> bool propose(const Model& f,Box x,Stats& s,
                                   const std::vector<Cert>& old,Cert& out){
    if constexpr(std::is_same_v<Model,Truss>){
        unsigned frame=frame_for(f,x);
        if(frame && newton(Local(f,frame),local_start_point(x,frame),s,old,out))return true;
    }
    return newton(f,x.mid(),s,old,out);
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
        byte(stream,c->descriptor());byte(stream,c->kind==Side::inside?1:0);
    }
}
inline void add(std::vector<Cert>& list,Stats& s,const Cert& c){
    list.push_back(c);++s.accepted;
    s.polar+=c.frame!=0;
    s.faces+=c.faces;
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
        if(f.far(x)||f.side(x)==Side::outside||radial_empty(f,x)){write_node(stream,'G');++s.geometric;continue;}
        if(known(f,x,list)){write_node(stream,'U');++s.covered;continue;}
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
        if(got&&covers(f,x,c)){write_node(stream,'U',w);++s.covered;continue;}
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
