"""Independent replay of partition, graph certificates, slopes, and maximum."""
import argparse,hashlib,json,re,subprocess,sys,time
from fractions import Fraction as F
from pathlib import Path
from arithmetic import V,K,iv,bounds,unpack
import reader_fields
from entry import CFG,DIR,dump
def need(condition,reason):
    if not condition:raise ValueError(reason)
def exact(q):
    x=F(q);need((x*K).denominator==1,"nondyadic proof coordinate");return x
class Replay:
    def __init__(self,kernel=reader_fields.evaluate):
        self.kernel=kernel;self.calls=0
    def call(self,x,h,full):
        need(self.calls<CFG["resource_estimate"]["reader_calls"],"reader evaluation cap")
        self.calls+=1;return self.kernel(x,h,full)[0]
    def graph(self,row):
        l,u=map(exact,row["X"]);need(l<=u,"box order")
        x=bounds(l,u);c=iv(exact(row["c"]));need(0<=c.l<=c.u<=K,"graph center")
        rr=self.call(x,c,False)
        radius=2*max(abs(rr.l-c.l),abs(rr.u-c.u))
        h=V(max(0,c.l-radius),min(K,c.u+radius))
        h.clip(unpack(row["h"]))
        f=self.call(x,h,True)
        for k in f:f[k].clip(unpack(row["fields"][k]))
        return f
def audit(replay,rows,result):
    need(result["status"]=="COVERED","producer did not close the claim")
    lo,hi=map(F,CFG["core"]);n=CFG["initial_slabs"];step=(hi-lo)/n
    stack=[(j,"",lo+j*step,lo+(j+1)*step) for j in reversed(range(n))]
    anchor=None;leaves=[];slopes={};final=None;visited=0;summed=0
    for row in rows:
        kind=row["role"];l,u=map(exact,row["X"])
        need(isinstance(row["calls"],int) and 2<=row["calls"]<=42,"producer graph count")
        summed+=row["calls"];f=replay.graph(row)
        if kind=="anchor":
            need(anchor is None and not visited and l==u==F(CFG["anchor"]),"anchor")
            anchor=min(f["mu"].l,unpack(row["fields"]["mu"]).l)
            need(F(anchor,K)>F(CFG["tail_ceiling"]),"tails not excluded")
        elif kind=="node":
            need(anchor is not None and bool(stack),"unexpected node")
            j,p,a,b=stack.pop();visited+=1
            need((row["index"],row["path"],l,u)==(j,p,a,b) and visited<=CFG["max_visits"],"partition")
            kind=row["tag"]
            if kind=="SPLIT":
                need(len(p)<CFG["max_depth"],"split depth")
                m=(a+b)/2;stack.extend(((j,p+"1",m,b),(j,p+"0",a,m)));continue
            cond={"LOW":f["mu"].u<anchor,"RISING":f["tangent"].l>0,
                  "FALLING":f["tangent"].u<0,"CONCAVE":f["curvature"].u<0}
            need(cond.get(kind,False),"reader did not certify "+kind)
            leaves.append((a,b,kind,f["curvature"].u))
        elif kind=="slope":
            need(not stack and final is None and l==u,"slope order")
            old=unpack(row["fields"]["tangent"]).sign()
            if old:need(old==f["tangent"].sign(),"slope not independently certified")
            slopes[l]=f["tangent"].sign()
        elif kind=="maximum":
            need(not stack and final is None and [str(l),str(u)]==result["X"],"final interval")
            final=(l,u,f)
        else:raise ValueError("unknown ledger row")
    need(not stack and final is not None and anchor is not None and visited==result["visited"],"incomplete ledger")
    need(summed==result["calls"]<=CFG["resource_estimate"]["solver_calls"],"producer count")
    cand=[(a,b) for a,b,tag,_ in leaves if tag=="CONCAVE"];need(bool(cand),"no candidate")
    first,last=cand[0][0],cand[-1][1]
    need(all(c<0 for a,b,_,c in leaves if first<b and a<last),"retained hull is not concave")
    l,u,f=final
    need(first<=l<u<=last and u-l<=F(CFG["root_bracket_width"]),"final bracket outside hull")
    for p,sg in ((first,1),(last,-1),(l,1),(u,-1)):need(slopes.get(p)==sg,"missing endpoint witness")
    y=f["y"];mu=f["mu"];need(mu.l>0,"nonpositive maximum")
    d=(4/(3*mu)).root(3);z=bounds(l,u)
    vals={"mu":mu,"a2/a1":y.root(2),"a3/a1":z.root(2),"d/Rprime":d}
    need(vals["a2/a1"].l**2<=y.l*K and vals["a2/a1"].u**2>=y.u*K,"middle-axis square")
    need(vals["a3/a1"].l**2<=z.l*K and vals["a3/a1"].u**2>=z.u*K,"short-axis square")
    need(3*mu.u*d.l**3<=4*K**4 and 3*mu.l*d.u**3>=4*K**4,"distance cube")
    for k,v in vals.items():
        claimed=unpack(result["bounds"][k])
        need(claimed.l<=v.l<=v.u<=claimed.u and F(claimed.u-claimed.l,K)<=F(CFG["desired_width"]),"published bounds "+k)
    return {"status":"VERIFIED","bounds":result["bounds"],"reader_calls":replay.calls}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("run",type=Path);ap.add_argument("report",type=Path);a=ap.parse_args()
    subprocess.run(["sha256sum","--quiet","-c","SHA256SUMS.txt"],cwd=DIR,check=True)
    t=time.process_time();s=Replay()
    try:
        source=a.run/"ledger.jsonl";result=json.loads((a.run/"result.json").read_text())
        ident=json.loads((a.run/"identity.json").read_text())
        need(ident["source_manifest"]==hashlib.sha256((DIR/"SHA256SUMS.txt").read_bytes()).hexdigest(),"source identity")
        need(bool(re.fullmatch("[a-f0-9]{40}",ident["approval"])),"approval format")
        need(hashlib.sha256(source.read_bytes()).hexdigest()==result["ledger_sha256"],"ledger digest")
        with source.open() as f:out=audit(s,map(json.loads,f),result)
    except (ValueError,ArithmeticError,KeyError,IndexError,TypeError,OSError) as ex:out={"status":"UNCONFIRMED","reason":str(ex)}
    out.update(cpu=time.process_time()-t,reader_calls=s.calls,grade=CFG["grade"])
    dump(a.report,out);print(json.dumps(out));return 0 if out["status"]=="VERIFIED" else 2
if __name__=="__main__":sys.exit(main())
