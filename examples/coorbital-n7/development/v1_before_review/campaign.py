"""Bounded producer and reader; a partial covering tree never implies a root count."""
from collections import Counter
from fractions import Fraction
from interval import CFG,S
from geometry import CHART,charts,split
from certify import Incomplete,classify,prepare


class Budget(Exception): pass


class Meter:
    def __init__(self,cap): self.cap,self.used=cap,0
    def visit(self):
        if self.used>=self.cap: raise Budget('decision limit')
        self.used+=1


def forest(mode,chart_map):
    name={'naive':'A','geo':'O'}[mode]
    return [(name,'',chart_map[name].initial)]


def children(stack,name,path,X):
    left,right=split(X)
    stack.extend([(name,path+'1',right),(name,path+'0',left)])


def frontier(pending):
    hist=Counter(len(p) for _,p in pending)
    volume=sum((Fraction(1,1<<len(p)) for _,p in pending),Fraction(0))
    return {'pending_boxes':len(pending),'depth_histogram':{str(d):hist[d] for d in sorted(hist)},
            'max_depth':max(hist,default=None),'initial_box_volume_fraction':[volume.numerator,volume.denominator],
            'volume_denominator_description':'initial chart rectangle, not the physical ordered domain'}


def summary(status,meter,certs,tags,why=None,pending=None):
    pending=pending or []
    return {'status':status,'calls':meter.used,'cap':meter.cap,'classes':list(certs),
            'count':len(certs) if status in ('COVERED','VERIFIED') else None,
            'nodes':dict(tags),'reason':why,'pending':pending,'frontier':frontier(pending)}


def make(mode,toy,cap,emit,profile=CFG):
    cm=charts(profile); meter=Meter(cap); stack=forest(mode,cm); certs={}; tally=Counter()
    try:
        certs=prepare(toy,False,meter.visit,emit,profile,cm['A'])
        while stack:
            name,path,X=stack[-1]
            meter.visit()
            tag=classify(cm[name],X,toy,False,certs)
            if tag is None and len(path)>=CFG['depth']: raise Incomplete('depth at '+name+' '+path)
            if tag is None:
                new=[]; children(new,name,path,X)
            emit({'kind':'node','chart':name,'path':path,'tag':tag or 'SPLIT'})
            tally[tag or 'SPLIT']+=1; stack.pop()
            if tag is None: stack.extend(new)
        return summary('COVERED',meter,certs,tally)
    except (Budget,Incomplete,ArithmeticError) as exc:
        return summary('BUDGET' if isinstance(exc,Budget) else 'UNRESOLVED',meter,certs,tally,str(exc),
                       [(c,p) for c,p,_ in reversed(stack)])


def replay_leaf(ch,X,want,toy,certs,meter,limit,observe=None):
    todo=[(X,0)]
    while todo:
        box,depth=todo.pop(); meter.visit()
        seen=classify(ch,box,toy,True,certs)
        if observe: observe({'kind':'reader_leaf','box':box,'extra_depth':depth,'claim':want,'decision':seen})
        if seen in ('NO','OUT') or (seen==want and want in certs): continue
        if depth>=limit: return False
        a,b=split(box); todo.extend([(b,depth+1),(a,depth+1)])
    return True


def check(mode,toy,cap,source,records,extra=None,emit=None,profile=CFG):
    cm=charts(profile); meter=Meter(cap); tally=Counter(); certs={}; stack=forest(mode,cm)
    extra=CFG['reader_extra_depth'] if extra is None else extra
    try:
        attempts=[]; certs=prepare(toy,True,meter.visit,attempts.append,profile,cm['A'])
        if emit:
            for trial in attempts: emit(trial)
        it=iter(records); first=next(it,None)
        for trial in attempts:
            if first is None or first.get('kind')!='trial': raise Incomplete('missing source witness trial')
            if (first['id'],first['radius_bits'])!=(trial['id'],trial['radius_bits']): raise Incomplete('changed witness')
            a,b=first['witness'],trial['witness']
            if bool(a)!=bool(b): raise Incomplete('unconfirmed witness')
            if a:
                if a['id']!=trial['id'] or list(map(tuple,a['X']))!=list(b['X']) or tuple(a['max_gap'])!=b['max_gap']:
                    raise Incomplete('witness coordinate or class mismatch')
                if not (0<=a['q']<S and len(a['K'])==len(b['X']) and
                        all(l<c<=d<h for (l,h),(c,d) in zip(b['X'],a['K']))):
                    raise Incomplete('invalid source inclusion record')
            first=next(it,None)
        while first is not None:
            if not stack: raise Incomplete('extra node')
            c,path,X=stack.pop()
            if (first['kind'],first['chart'],first['path'])!=('node',c,path): raise Incomplete('broken partition')
            tag=first['tag']; tally[tag]+=1
            if tag=='SPLIT':
                meter.visit()
                if len(path)>=CFG['depth']: raise Incomplete('invalid split depth')
                children(stack,c,path,X)
            else:
                observe=None if emit is None else lambda e:emit({'chart':c,'path':path,**e})
                if tag not in ('NO','OUT',*certs) or not replay_leaf(cm[c],X,tag,toy,certs,meter,extra,observe):
                    raise Incomplete('unconfirmed leaf '+c+' '+path+' '+str(tag))
            first=next(it,None)
        if source['calls']!=len(attempts)+sum(tally.values()): raise Incomplete('source decision count mismatch')
        if dict(tally)!=source['nodes'] or source['classes']!=list(certs): raise Incomplete('source summary mismatch')
        pending=[(c,p) for c,p,_ in reversed(stack)]
        if list(map(tuple,source['pending']))!=pending or source['frontier']!=frontier(pending):
            raise Incomplete('frontier or volume mismatch')
        if source['status']=='BUDGET':
            if source['count'] is not None or not stack or source['calls']!=source['cap']:
                raise Incomplete('invalid BUDGET summary')
            return summary('PARTIAL_VERIFIED',meter,certs,tally,'source decision limit; no total count',pending)
        if source['status']!='COVERED' or stack or source['count']!=len(certs):
            raise Incomplete('missing coverage or wrong class count')
        return summary('VERIFIED',meter,certs,tally)
    except (Budget,Incomplete,KeyError,TypeError,IndexError,ValueError,ArithmeticError) as exc:
        return summary('BUDGET' if isinstance(exc,Budget) else 'UNCONFIRMED',meter,certs,tally,str(exc))
