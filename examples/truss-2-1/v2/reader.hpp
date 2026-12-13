#pragma once
#include "engine.hpp"
namespace truss {
// Recursive prefix parser. No solve(), propose(), Newton iteration or load history.
template<class Model> struct Reader {
    const Model& f;
    std::istream& input;
    Limit lim;
    Stats s{};
    std::vector<Cert> list{};
    void visit(Box x,unsigned h){
        if(s.state!='C')return;
        if(s.nodes==lim.nodes){s.state='N';return;}
        ++s.nodes;s.peak=std::max(s.peak,h);
        unsigned t=take(input);bool witness=t>=128;char tag=char(t&127);
        auto leaf=[&](char code){require(!witness&&tag==code,"wrong exclusion or priority");};
        if(f.hole){leaf('H');s.state='H';return;}
        if(f.far(x)||f.side(x)==Side::outside||radial_empty(f,x)){leaf('G');++s.geometric;return;}
        if(known(f,x,list)){leaf('U');++s.covered;return;}
        bool smooth=f.smooth(x);
        if(smooth&&f.measure(x).misses(f.Q)){leaf('F');++s.direct;return;}
        if(smooth&&emptyK(f,x)){leaf('K');++s.kraw;return;}
        bool tries=smooth&&eligible(x,h);
        s.tries+=tries;
        if(witness){
            require(tries,"unexpected witness");
            Pt z{real(input),real(input)},d{real(input),real(input)};
            unsigned desc=take(input),inside=take(input);
            Cert c;
            require(restore(f,x,z,desc>>4,list,c),"unproved witness");
            require(c.d.x==d.x && c.d.y==d.y && c.descriptor()==desc &&
                    inside==unsigned(c.kind==Side::inside),"witness mismatch");
            add(list,s,c);
            if(covers(f,x,c)){require(tag=='U',"new cover");++s.covered;return;}
        }
        if(h==lim.depth){
            s.state=!smooth?'S':(f.side(x)==Side::crossing?'L':'D');
            require(tag==s.state,"depth reason");return;
        }
        Box lo,hi;
        if(!split(x,lo,hi)){require(tag=='Z',"stalled");s.state='Z';return;}
        require(tag=='B',"expected split");++s.splits;
        visit(lo,h+1);visit(hi,h+1);
    }
    Stats read(){
        visit(f.start,0);
        require(take(input)=='!' && take(input)==unsigned(s.state),"cell footer");
        if(s.state=='C')require(s.geometric+s.covered+s.direct+s.kraw==s.splits+1,"leaf count");
        return s;
    }
};
} // namespace
