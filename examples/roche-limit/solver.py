"""One-dimensional coverage of the full equilibrium sequence, research PC only."""
import argparse,hashlib,json,re,subprocess,sys,time
from fractions import Fraction as F
from pathlib import Path
import fields
from arithmetic import V,K,iv,bounds
from entry import CFG,DIR,dump,readgate
class Incomplete(Exception):pass
def widen_output(v):
    # Human-reported bounds can also be checked by a different integration rule.
    step=1<<(68-22)
    return V((v.l//step)*step,-((-v.u)//step)*step)
def output_ranges(x,f):
    if f["mu"].l<=0:raise Incomplete("nonpositive maximum enclosure")
    values=[f["mu"],f["y"].root(2),x.root(2),(4/(3*f["mu"])).root(3)]
    return {k:widen_output(v) for k,v in zip(("mu","a2/a1","a3/a1","d/Rprime"),values)}
class Engine:
    def __init__(self,kernel=fields.evaluate):
        self.kernel=kernel;self.calls=0
    def call(self,x,h,full):
        if self.calls>=CFG["resource_estimate"]["solver_calls"]:raise Incomplete("solver call cap")
        self.calls+=1;return self.kernel(x,h,full)[0]
    def graph(self,l,u):
        x=bounds(l,u);c=V(F(1,2));start=self.calls
        for _ in range(CFG["graph_iterations"]):
            r=self.call(x,c,False)
            nc=r.clip(bounds(0,1)).mid()
            near=abs(nc.l-c.l)<=K//2**40
            c=nc
            if near:break
        r=self.call(x,c,False);rad=2*max(abs(r.l-c.l),abs(r.u-c.l))
        h=V(max(0,c.l-rad),min(K,c.u+rad))
        f=self.call(x,h,True)
        return f,{"X":[str(l),str(u)],"c":c.pack()[0],"h":h.pack(),
                  "fields":{k:v.pack() for k,v in f.items()},"calls":self.calls-start}
def classify(f,level):
    if f["mu"].u<level:return "LOW"
    if f["tangent"].l>0:return "RISING"
    if f["tangent"].u<0:return "FALLING"
    if f["curvature"].u<0:return "CONCAVE"
    return "SPLIT"
def cover(engine,emit):
    def evaluate(role,l,u,**extra):
        f,row=engine.graph(l,u);emit({"role":role,**row,**extra});return f
    pivot=F(CFG["anchor"]);anchor=evaluate("anchor",pivot,pivot)["mu"].l
    if F(anchor,K)<=F(CFG["tail_ceiling"]):raise Incomplete("interior witness below tail ceiling")
    left,right=map(F,CFG["core"]);n=CFG["initial_slabs"];w=(right-left)/n
    pending=[(j,"",left+w*j,left+w*(j+1)) for j in reversed(range(n))]
    leaves=[];visits=0
    while pending:
        j,path,l,u=pending.pop()
        if visits>=CFG["max_visits"]:raise Incomplete("physical visit cap")
        visits+=1;f,row=engine.graph(l,u);tag=classify(f,anchor)
        emit({"role":"node","index":j,"path":path,"tag":tag,**row})
        if tag=="SPLIT":
            if len(path)>=CFG["max_depth"]:raise Incomplete("depth cap")
            mid=(l+u)/2;pending.extend([(j,path+"1",mid,u),(j,path+"0",l,mid)])
        else:leaves.append((l,u,tag,f["curvature"].u))
    cand=[(l,u) for l,u,tag,_ in leaves if tag=="CONCAVE"]
    if not cand:raise Incomplete("no retained stationary interval")
    a,b=cand[0][0],cand[-1][1]
    if any(curv>=0 for l,u,_,curv in leaves if a<u and l<b):
        raise Incomplete("strict concavity not shown throughout retained hull")
    def slope(x):return evaluate("slope",x,x)["tangent"].sign()
    if slope(a)!=1 or slope(b)!=-1:raise Incomplete("hull endpoint signs")
    for _ in range(CFG["refine_steps"]):
        if b-a<=F(CFG["root_bracket_width"]):break
        olda,oldb=a,b;m=(a+b)/2
        sg=slope(m)
        if sg>0:a=m
        elif sg<0:b=m
        else:
            for t in ((3*olda+oldb)/4,(olda+3*oldb)/4):
                s=slope(t)
                if s>0:a=max(a,t)
                elif s<0:b=min(b,t)
        if a>=b:raise ValueError("incompatible strict endpoint signs")
        if (a,b)==(olda,oldb):raise Incomplete("no signed refinement")
    if b-a>F(CFG["root_bracket_width"]):raise Incomplete("refinement cap")
    f=evaluate("maximum",a,b)
    vals=output_ranges(bounds(a,b),f)
    if any(F(v.u-v.l,K)>F(CFG["desired_width"]) for v in vals.values()):
        raise Incomplete("final output width")
    return {"status":"COVERED","X":[str(a),str(b)],"bounds":{k:v.pack() for k,v in vals.items()},"visited":visits}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("out",type=Path);ap.add_argument("--execution-approval",required=True)
    a=ap.parse_args()
    subprocess.run(["sha256sum","--quiet","-c","SHA256SUMS.txt"],cwd=DIR,check=True)
    prior=json.loads((DIR/"entry_results/identity.json").read_text())["code"]
    if not re.fullmatch("[0-9a-f]{40}",a.execution_approval) or a.execution_approval in {prior,CFG["base"]}:
        ap.error("separate Judge production approval commit required")
    if readgate(DIR/"entry_results")["gate"]!="PASS":raise SystemExit("entry did not pass")
    a.out.mkdir(exist_ok=False);engine=Engine();tic=time.process_time()
    dump(a.out/"identity.json",{"approval":a.execution_approval,"grade":CFG["grade"],
         "source_manifest":hashlib.sha256((DIR/"SHA256SUMS.txt").read_bytes()).hexdigest(),"entry":prior})
    with (a.out/"ledger.jsonl").open("x",buffering=1) as log:
        def emit(row):log.write(json.dumps(row,sort_keys=True)+"\n")
        try:result=cover(engine,emit)
        except Incomplete as ex:result={"status":"PARTIAL","reason":str(ex)}
        except (ValueError,ArithmeticError) as ex:result={"status":"INVALID","reason":str(ex)}
    result.update(calls=engine.calls,cpu=time.process_time()-tic,grade=CFG["grade"],
        ledger_sha256=hashlib.sha256((a.out/"ledger.jsonl").read_bytes()).hexdigest())
    dump(a.out/"result.json",result)
    print(json.dumps(result));return 0 if result["status"]=="COVERED" else 2
if __name__=="__main__":sys.exit(main())
