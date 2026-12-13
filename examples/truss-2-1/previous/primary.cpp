#include "stream.hpp"
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string_view>
using namespace truss;
using std::string;
namespace {
void lock(const string& path){
    FILE* f=std::fopen(path.c_str(),"wx");require(f!=nullptr,"stop: existing or unwritable marker");
    require(std::fclose(f)==0,"marker write");
}
void print_box(Box b){
    std::cout<<"[["<<b.x.l<<","<<b.x.h<<"],["<<b.y.l<<","<<b.y.h<<"]]";
}
void entry(){
    lock("entry_results/entry.once");
    std::cout<<std::setprecision(17);
    Truss f(true,false,{{0},{0}});
    I h=rat(1,5);Pt z{0,h.mid()};Pt d{0x1p-14,0x1p-14};
    Center t;Cert c;
    require(center(f,z,t)&&prove(f,z,d,t,{},c),"entry proof");
    require(c.kind==Side::inside&&Box{0,h}.strict(c.B),"entry domain");
    std::cout<<"{\"L\":["<<f.L.l<<","<<f.L.h<<"],\"B\":";
    print_box(c.B);std::cout<<",\"K\":";print_box(c.K);
    std::cout<<",\"q\":"<<c.q<<",\"U\":";print_box(c.U);
    std::cout<<",\"q_U\":"<<c.qU<<",\"growth\":"<<c.growth<<",\"formula\":[";
    Box points[]={{rat(3,5),rat(4,5)},{rat(-2,5),rat(-3,10)},{rat(5,4),0},{0,h}};
    bool first=true;
    for(Box p:points){
        require(f.smooth(p),"entry point");
        if(!first)std::cout<<",";
        first=false;
        std::cout<<"{\"p\":";print_box(p);
        std::cout<<",\"naive\":";f.geo=false;print_box(f.measure(p));
        std::cout<<",\"geo\":";f.geo=true;print_box(f.measure(p));
        std::cout<<",\"common\":";print_box(f.value(p));std::cout<<"}";
    }
    std::cout<<"]}\n";require(std::cout.good(),"entry output");
}
bool approval(std::string_view v){
    return v.size()==40&&v.find_first_not_of("0123456789abcdef")==std::string_view::npos &&
           v!="c9cd52c8c1015b1d5db9be511b0622d15347628e"&&v!=string(40,'0');
}
}
int main(int argc,char** argv)try{
    environment();
    if(argc==3&&string(argv[1])=="entry"&&string(argv[2])=="TRUSS_2_1_PRIMARY_PREREG_APPROVAL"){
        entry();return 0;
    }
    require(argc==8 && string(argv[6])=="--judge-execution" && approval(argv[7]),
            "requires a separate Judge execution ruling; use pc.py");
    string cmd=argv[1],region=argv[2],setting=argv[3];
    require((cmd=="solver"||cmd=="reader")&&(region=="physical"||region=="global")
            &&(setting=="naive"||setting=="geo"),"mode");
    bool physical=region=="physical", geo=setting=="geo";
    lock(string(argv[5])+"/stage.once");
    string header=string("TR21v1")+(physical?'P':'G')+(geo?'g':'n');
    campaign(cmd=="reader",header,64,[&](int i,int j){
        return Truss::cell(physical,geo,i,j);
    },argv[4],argv[5]);
    return 0;
}catch(const std::exception& e){std::cerr<<"STOP "<<e.what()<<"\n";return 1;}
