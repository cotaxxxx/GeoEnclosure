#include "stream.hpp"
#include <iostream>
#include <sstream>
#include <random>
using namespace truss;
namespace {
bool holds(I a,long double x){return a.l<=x && x<=a.h;}
void setting_smoke(){
    const Setting n=parse_setting("naive"),d=parse_setting("domain"),g=parse_setting("geo");
    require(!local_start(n)&&local_start(d)&&local_start(g),"start switch");
    require(!geo_force(n)&&!geo_force(d)&&geo_force(g),"force switch");
    for(bool phys:{true,false}){
        auto prefix=std::string(phys?"TR21v2P":"TR21v2G");
        require(ledger_header(phys,n)==prefix+"n" && ledger_header(phys,d)==prefix+"d"
                && ledger_header(phys,g)==prefix+"g","ledger code");
    }
    bool rejected=false;
    try{(void)parse_setting("other");}catch(const std::runtime_error&){rejected=true;}
    require(rejected,"unregistered setting");
    // Artificial rectangles, never make a campaign cell or evaluate a truss force.
    auto same=[](Box a,Box b){return a.in(b)&&b.in(a);};
    unsigned cases=0;
    for(bool phys:{true,false})for(bool neg:{true,false})for(bool near:{true,false}){
        I px=near?I(0,.007):I(.09,.11);
        Box q{neg?-px:px,I(-.003,.004)};
        auto make=[&](Setting s){return Truss::from_load(phys,s,q,.25,.125,neg);};
        auto a=make(n),b=make(d),c=make(g);
        require(same(b.start,c.start)&&b.start.strict(a.start),"domain endpoints");
        require(!a.geo&&!b.geo&&c.geo,"force dispatch");
        for(auto f:{a,b,c}){
            require(same(q,f.Q)&&f.la==a.la&&f.lb==a.lb&&f.hole==a.hole,"shared load and bounds");
        }
        I x=neg?-b.start.x:b.start.x;
        require((near?(phys?x.l==0:x.l<0):x.l>0),"oriented lower bound");
        ++cases;
    }
    std::cout<<"three_settings headers=6/6 unknown_rejected off_grid_start_and_force_flags="
             <<cases<<"/8 PASS\n";
}
void smoke(){
    setting_smoke();
    unsigned arith=0,partials=0;
    std::mt19937 rng(12132026);
    for(int j=0;j<4096;++j){
        auto val=[&](){return (int(rng()%8192)-4096)/1024.;};
        I a=hull(val(),val()),b=hull(val(),val());
        long double x=a.mid(),y=b.mid();
        require(holds(a+b,x+y)&&holds(a-b,x-y)&&holds(a*b,x*y)&&
                holds(sq(a),x*x)&&holds(norm(a,b),std::sqrt(x*x+y*y)),"basic enclosure");
        if(!b.zero())require(holds(a/b,x/y),"division");
        ++arith;
        if(a.zero()&&b.zero())continue;
        I d=diagonal(a,b),m=mixed(a,b),c=cosine(a,b);
        for(double u:{a.l,a.mid(),a.h})for(double w:{b.l,b.mid(),b.h}){
            long double t=u,z=w,r=std::sqrt(t*t+z*z);
            require(holds(d,t*t/(r*r*r))&&holds(m,t*z/(r*r*r))&&holds(c,t/r),"projection bounds");
            ++partials;
        }
    }
    Box x{{-1,1},{-1,1}},lo,hi;
    require(split(x,lo,hi)&&lo.x.h==0&&hi.x.l==0&&lo.y.h==1,"tie break");
    bool failed=false;
    try{(void)(I(1)/sym(1));}catch(const std::runtime_error&){failed=true;}
    require(failed,"zero division");
    require(down(0)<0&&up(0)>0&&sq(sym(1)).l==0&&root(0).l==0,"outward zero");
    require(!I(0).strict({0,1})&&!I(0).misses({0,1}),"closed boundaries");
    std::cout<<"arithmetic_boxes "<<arith<<"\nprojection_samples "<<partials
             <<"\nsplit_zero_division_rounding_closed PASS\n";
}
struct Poly {
    Box Q,start{sym(1),sym(1)};
    bool hole=false;
    int filter=0;
    bool smooth(Box)const{return true;}
    bool far(Box)const{return false;}
    Side side(Box p)const{
        if(!filter)return Side::inside;
        if(p.x.h<0)return Side::outside;
        return p.x.l>=0?Side::inside:Side::crossing;
    }
    Box value(Box x)const{return {sq(x.x),x.y};}
    Box measure(Box x)const{return value(x);}
    Mat jac(Box x)const{return {2*x.x,0,0,1};}
};
struct OneSpring {
    Box Q{{1.99,2.01},{.14,.16}},start{sym(4),sym(4)};
    bool hole=false;
    bool smooth(Box x)const{return norm(x.x,x.y).l>0;}
    bool far(Box x)const{return norm(x.x,x.y).h<(norm(Q.x,Q.y)-1).l;}
    Side side(Box)const{return Side::inside;}
    Box value(Box x)const{
        I r=norm(x.x,x.y);return {x.x-x.x/r,x.y-x.y/r};
    }
    Box measure(Box x)const{
        I r=norm(x.x,x.y);
        return {(r-1)*(x.x/r),(r-1)*(x.y/r)};
    }
    Mat jac(Box x)const{
        Mat t=projection({x.x,x.y,norm(x.x,x.y)});
        return {1-t.a,-t.b,-t.c,1-t.d};
    }
};
template<class T>Stats replay(const T& f,std::string data,Limit limit){
    std::istringstream i(data);
    Reader<T> r{f,i,limit};
    Stats read=r.read();
    require(i.peek()==EOF,"trailing bytes");
    return read;
}
template<class T>void trial(std::string name,const T& f,int k,char state,Limit lim={},bool tamper=false){
    std::ostringstream o;
    Stats s=solve(f,o,lim);
    auto data=o.str();
    Stats read=replay(f,data,lim);
    std::cout<<name<<" state="<<s.state<<" count="<<s.count()<<" nodes="<<s.nodes
             <<" attempts="<<s.tries<<" updates="<<s.steps<<" certificates="<<s.accepted<<"\n";
    require(k==s.count()&&s.state==state&&s.count()==read.count()&&s.state==read.state&&
            s.nodes==read.nodes&&s.tries==read.tries&&s.accepted==read.accepted,"trial "+name);
    if(!tamper)return;
    auto reject=[&](const std::string& bytes){
        bool rejected=false;
        try{replay(f,bytes,lim);}catch(const std::runtime_error&){rejected=true;}
        require(rejected,"corruption passed");
    };
    reject(data.substr(0,data.size()-1));reject(data+"x");
    auto copy=data;copy[0]='G';reject(copy);
    auto it=std::find_if(data.begin(),data.end(),[](unsigned char c){return c>=128;});
    require(it!=data.end(),"no certificate");
    size_t off=it-data.begin();
    copy=data;copy.at(off+17)^=1;reject(copy);
    copy=data;copy.at(off+34)^=1;reject(copy);
    copy=data;copy.at(off+33)^=1;reject(copy);
    std::cout<<"tamper_rejected 6/6\n";
}
// All the synthetic quadratic loads obey |x| <= sqrt(.31), |y| <= .02
// at every root. Use the registered start switch, without any truss data.
Poly polynomial(Setting s){
    Poly f{{{.29,.31},{-.02,.02}}};
    if(local_start(s))f.start={sym(.75),sym(.25)};
    return f;
}
OneSpring spring(Setting s){
    OneSpring f;
    // P = p - p/|p| implies p lies in Q + [-1,1]^2.
    if(local_start(s))f.start=f.Q+Box{sym(1),sym(1)};
    return f;
}
// The span of roots is much wider than the closed edge leaf used to propose a root.
struct Soft {
    Box Q{{0,.125},sym(1./512)},start{{0,.125},sym(.125)};
    bool hole=false;
    bool smooth(Box)const{return true;}
    bool far(Box)const{return false;}
    Side side(Box)const{return Side::inside;}
    Box value(Box b)const{return {b.x,b.y/64};}
    Box measure(Box b)const{return value(b);}
    Mat jac(Box)const{return {1,0,0,1./64};}
};
void broad(){
    Soft f;
    trial("soft_all",f,1,'C');
    constexpr double w=0x1p-16;
    Box x{{0,w},{.125-w,.125}};
    Cert c;Stats s;
    require(eligible(x,32)&&propose(f,x,s,{},c),"edge proposal");
    require(covers(f,x,c)&&f.start.in(c.B)&&!point(c.z).in({x.x+sym(w),x.y+sym(w)}),
            "old leaf guard should reject");
    std::ostringstream stream;
    write_node(stream,'U',&c);
    std::istringstream src(stream.str());
    Reader<Soft> r{f,src,{}};
    r.visit(x,32);
    require(r.s.covered==1&&r.s.accepted==1&&src.peek()==EOF,"deep leaf readback");
    Cert duplicate;
    require(!at_seed(f,c.z,{c},duplicate),"duplicate accepted");
    std::cout<<"edge depth=32 width=2^-16 root_span_y/leaf=16384 old_guard_reject=1 readback=1 duplicate_rejected=1\n";

    Poly h{{{.05,.45},sym(.01)}};
    h.filter=1;
    Cert a;
    require(at_seed(h,{.5,0},{},a)&&a.faces&&!a.K.strict(a.B),"face-only witness");
    require(holds(a.B.x,std::sqrt(.05L))&&holds(a.B.x,std::sqrt(.45L)),"face bounds");
    trial("positive_wide_square",h,1,'C');
    std::cout<<"face_only=1 d_x="<<a.d.x<<" d_y="<<a.d.y<<"\n";
}
Truss short_problem(int c,Setting setting){
    // Artificial height 3/4 (L=5/4), local problem only. No grid calls.
    constexpr double a=0x1p-12;
    I qx=I(-.5+2*a)+sym(a/2);
    Truss f(false,geo_force(setting),{c>0?qx:-qx,sym(1./512)});
    f.L=1.25;f.a=1;f.b=1.5;
    f.la=f.bound(-1);f.lb=f.bound(1);f.hole=(f.la<=0||f.lb<=0);
    I x=I(1)+I(a/2,2*a);
    f.start={c>0?x:-x,sym(a/4)};
    return f;
}
void tiny(int c,Setting setting){
    Truss f=short_problem(c,setting);
    require(!f.hole,"artificial clearance");
    std::ostringstream out;
    auto s=solve(f,out);
    auto data=out.str();
    auto v=replay(f,data,{});
    require(s.count()==1&&s.polar==1&&v.count()==1&&v.polar==1&&s.nodes==v.nodes,"short rod count");
    auto i=std::find_if(data.begin(),data.end(),[](unsigned char z){return z>=128;});
    require(i!=data.end(),"missing polar witness");
    size_t at=i-data.begin();
    auto bad=data;bad.at(at+33)^=0x10;
    bool rejected=false;
    try{replay(f,bad,{});}catch(const std::runtime_error&){rejected=true;}
    require(rejected,"frame tampering");
    Cert cert;Stats work;
    require(propose(f,f.start,work,{},cert)&&cert.frame==frame_for(f,f.start),"polar priority");
    Cert dupe;
    require(!at_seed(Local(f,cert.frame),cert.z,{cert},dupe),"polar duplicate");
    Local map(f,cert.frame);
    Box cross_zero{sym(.001),sym(.005)};
    require(map.side(cross_zero)==Side::inside,"positive radius from inside circle");
    Truss g=f;g.Q={c>0?I(-.6):I(.6),0};
    require(Local(g,cert.frame).side(cross_zero)==Side::crossing,"negative extension accepted");
    require(radial_empty(g,f.start)&&!radial_empty(f,f.start),"radial exclusion");
    std::cout<<"short support="<<c<<" count="<<s.count()<<" nodes="<<s.nodes<<" local="<<s.polar
             <<" frame="<<cert.frame<<" readback=1 tamper_rejected=1 extension_checks=2 radial_checks=2\n";
}
void frame_checks(){
    unsigned checks=0;
    for(unsigned frame=1;frame<=8;++frame){
        Truss f=short_problem(support(frame),Setting::naive);
        Local chart(f,frame);
        for(double t:{-.375,0.,.375}){
            Box rt{{.125},{t}};
            Box x=chart.xy(rt);
            require(frame_for(f,x)==frame,"frame orientation");
            Pt z=local_start_point(x,frame);
            require(std::abs(z.x-.125)<1e-14&&std::abs(z.y-t)<1e-14,"inverse seed");
            require(!chart.value(rt).misses(f.value(x)),"point identity");
            // Compare to the chain rule at positive r, excluding nominal zeros.
            Mat J=f.jac(x),H=chart.jac(rt);
            Box u=direction(frame,t),r=J*u;
            Box angular=J*scaled(2*rt.x/(1+sq(rt.y)),rotate(u,1));
            require(!r.misses({H.a,H.c})&&!angular.misses({H.b,H.d}),"local Jacobian");
            Box ext{sym(.001),{t-.01,t+.01}};
            require(chart.smooth(ext)&&chart.value(ext).x.mag()<6&&
                    chart.jac(ext).a.mag()<6,"zero-length extension");
            ++checks;
        }
    }
    std::cout<<"chart orientation, identity, derivative, smooth extension "<<checks<<"/24 PASS\n";
}

void synthetic(Setting setting){
    std::cout<<"setting "<<static_cast<char>(setting)<<"\n";
    broad();
    tiny(-1,setting);tiny(1,setting);
    trial("one_spring",spring(setting),1,'C');
    Poly f=polynomial(setting);
    trial("quadratic",f,2,'C',{},true);
    trial("cap",f,-1,'N',{1,32});
    trial("depth",f,-1,'D',{8191,0});
    f.filter=1;trial("half_plane",f,1,'C');
    f.filter=0;f.Q.x={-.31,-.29};trial("empty",f,0,'C');
    f.Q.x=sym(.01);trial("fold",f,-1,'D');
    f.hole=true;trial("no_clearance",f,-1,'H');
}
}
int main(int argc,char** argv)try{
    environment();
    if(argc==6&&std::string(argv[1])=="fixture"){
        auto setting=parse_setting(argv[5]);
        auto make=[setting](int i,int j){
            Poly f=polynomial(setting);
            if(i==1)f.filter=1;
            if(j==1)f.Q.x=i==0?I(-.31,-.29):sym(.01);
            return f;
        };
        require(std::string(argv[2])=="reader"||std::string(argv[2])=="solver","fixture mode");
        campaign(std::string(argv[2])=="reader",std::string("TOY21v2")+static_cast<char>(setting),
                 2,make,argv[3],argv[4]);
        return 0;
    }
    require(argc==2,"tests smoke|synthetic");
    std::string cmd=argv[1];
    if(cmd=="smoke"){smoke();frame_checks();}
    else if(cmd=="synthetic"){
        for(auto name:{"naive","domain","geo"})synthetic(parse_setting(name));
    }else require(false,"test mode");
    std::cout<<"PASS\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
