#include "stream.hpp"
#include <iostream>
#include <sstream>
#include <random>
using namespace truss;
namespace {
bool holds(I a,long double x){return a.l<=x && x<=a.h;}
void smoke(){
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
void synthetic(){
    trial("one_spring",OneSpring{},1,'C');
    Poly f{{{.29,.31},{-.02,.02}}};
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
    if(argc==5&&std::string(argv[1])=="fixture"){
        auto make=[](int i,int j){
            Poly f{{{.29,.31},{-.02,.02}}};
            if(i==1)f.filter=1;
            if(j==1)f.Q.x=i==0?I(-.31,-.29):sym(.01);
            return f;
        };
        campaign(std::string(argv[2])=="reader","TOY_ONLY",2,make,argv[3],argv[4]);
        return 0;
    }
    require(argc==2,"tests smoke|synthetic");
    std::string cmd=argv[1];
    if(cmd=="smoke")smoke();else if(cmd=="synthetic")synthetic();else require(false,"test mode");
    std::cout<<"PASS\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
