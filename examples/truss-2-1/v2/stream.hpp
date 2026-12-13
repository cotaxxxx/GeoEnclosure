#pragma once
#include "reader.hpp"
#include <fstream>
#include <iostream>
namespace truss {
using std::string;
inline void row(std::ostream& out,int i,int j,const Stats& s,long long start,long long end){
    out<<i<<','<<j<<','<<s.state<<',';
    if(s.state=='C')out<<s.count();
    out<<','<<s.nodes<<','<<s.tries<<','<<s.peak<<','<<s.accepted<<','<<s.geometric
       <<','<<s.covered<<','<<s.direct<<','<<s.kraw<<','<<s.splits<<','<<start<<','<<end<<'\n';
}
template<class Make> void campaign(bool reader,const string& header,int n,Make model,const string& path,const string& folder){

    std::fstream ledger;
    ledger.open(path,std::ios::binary|(reader?std::ios::in:std::ios::out));
    require(ledger.good(),"ledger open");
    std::ofstream index(folder+"/cells.csv");
    index<<"i,j,state,k,nodes,proposals,max_depth,certificates,geometry,covered,force,krawczyk,splits,offset,end\n";

    if(reader){for(unsigned char c:header)require(take(ledger)==c,"header");}
    else ledger<<header;
    uint64_t steps=0,polar=0,faces=0;
    auto pos=[&]()->long long{return reader?ledger.tellg():ledger.tellp();};
    for(int j=0;j<n;++j){
        for(int i=0;i<n;++i){
            auto f=model(i,j);
            auto before=pos();
            Stats s;
            if(reader){ Reader<decltype(f)> audit{f,ledger,{}};s=audit.read(); }
            else s=solve(f,ledger);
            steps+=s.steps;polar+=s.polar;faces+=s.faces;
            auto after=pos();require(before>=8&&after>before,"ledger position");
            row(index,i,j,s,before,after);
        }
        if(!reader)ledger.flush();
        index.flush();require(ledger.good()&&index.good(),"stage flush");
        std::cerr<<"rows "<<j+1<<"/"<<n<<"\n";
    }
    if(reader){require(ledger.peek()==EOF&&!ledger.bad(),"trailing ledger");ledger.clear();}
    ledger.close();index.close();require(!ledger.fail()&&!index.fail(),"stage close");
    std::cout<<"{\"newton_updates\":"<<(reader?"null":std::to_string(steps))
             <<",\"polar_certificates\":"<<polar<<",\"face_certificates\":"<<faces<<"}\n";
}
}
