"""Exercise both campaign paths with an artificial parabola and a flat graph."""
import copy
from arithmetic import V,iv
from solver import Engine,cover,Incomplete
from reader import Replay,audit
def artificial(x,h,full):
    if not full:return iv(1)/2,{}
    return {"h-R":h-iv(1)/2,"mu":1-(x-iv(1)/2)*(x-iv(1)/2),"tangent":1-2*x,
            "curvature":iv(-2),"y":x},{}
def flat(x,h,full):
    v,st=artificial(x,h,full)
    if full:v.update(mu=iv(1),tangent=iv(0),curvature=iv(0))
    return v,st
def main():
    e=Engine(artificial);rows=[];r=cover(e,rows.append);r["calls"]=e.calls
    assert audit(Replay(artificial),rows,r)["status"]=="VERIFIED"
    for tamper in ("partition","endpoint","radius","range","count"):
        a=copy.deepcopy(rows);b=copy.deepcopy(r)
        if tamper=="partition":del a[10]
        elif tamper=="endpoint":a=[v for v in a if v["role"]!="slope"]
        elif tamper=="range":b["bounds"]["mu"]=["0","1/2"]
        elif tamper=="count":b["calls"]+=1
        else:a[-1]["X"][0]="0"
        try:audit(Replay(artificial),a,b)
        except ValueError:continue
        raise AssertionError("accepted altered certificate: "+tamper)
    try:cover(Engine(flat),lambda row:None)
    except Incomplete:pass
    else:raise AssertionError("flat maximum accepted")
    print("PASS: artificial peak, flat curve, five altered ledgers")
if __name__=="__main__":main()
