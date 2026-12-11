"""Bounded DFS and streaming verification. The reader never calls Newton."""
from collections import Counter
from fractions import Fraction
from interval import CFG,exact
from geometry import charts,split,physical,contained
from certify import classify,eligible,newton,near,trials,width
from io_record import encode


class Budget(Exception):
    pass


class Invalid(Exception):
    pass


def require(test,why):
    if not test: raise Invalid(why)


class Meter:
    def __init__(self,cap):
        self.used,self.cap=0,cap

    def visit(self):
        if self.used>=self.cap: raise Budget
        self.used+=1


def forest(mode,cm):
    names=['A'] if mode=='naive' else [k for k in cm if k!='A']
    return [(name,'',cm[name].initial) for name in reversed(names)]


def advance(stack,tag):
    name,path,X=stack.pop()
    if tag=='SPLIT':
        lo,hi=split(X)
        stack.extend([(name,path+'1',hi),(name,path+'0',lo)])


def frontier(stack,names):
    pending=[[c,p] for c,p,_ in reversed(stack)]
    stats={}
    for name in names:
        hist=Counter(len(p) for c,p in pending if c==name)
        vol=sum((Fraction(count,1<<d) for d,count in hist.items()),Fraction(0))
        stats[name]={'boxes':sum(hist.values()),'max_depth':max(hist,default=None),
                     'depth_histogram':{str(d):hist[d] for d in sorted(hist)},
                     'rectangle_fraction':[vol.numerator,vol.denominator]}
    return {'pending':pending,'pending_boxes':len(pending),'by_chart':stats}


class Totals:
    def __init__(self):
        self.tags=Counter()
        self.stats=Counter(dict(nodes=0,witness_trials=0,newton_calls=0,updates=0,
                                new=0,same=0,max_depth=0))

    def see(self,row):
        s=self.stats
        self.tags[row['tag']]+=1
        s['nodes']+=1
        s['max_depth']=max(s['max_depth'],len(row['path']))
        if 'seed' in row:
            s['newton_calls']+=1
            s['updates']+=row['seed']['updates']
            s['witness_trials']+=len(row['trials'])
            if row['match']: s[row['match'][0]]+=1

    def summary(self,mode,profile,stack,certs,status,cap):
        names=[n for n,_,_ in forest(mode,charts(profile))]
        scope=profile.get('scope_'+mode,'synthetic only')
        s=dict(self.stats)
        return dict(status=status,cap=cap,calls=s['nodes']+s['witness_trials'],tags=dict(self.tags),
                    scope=scope,mode=mode,satellites=profile['satellites'],grade=CFG['grade'],
                    count=None,representatives=list(certs),frontier=frontier(stack,names),**s)


def node_tag(ch,X,path):
    if len(path)>=CFG['depth_per_full_coordinate']*(ch.N-1) or width(X)<=1:
        return 'LIMIT'
    return 'SPLIT'


def make(mode,toy,cap,emit,profile=CFG):
    cm=charts(profile)
    meter,totals,certs=Meter(cap),Totals(),{}
    stack=forest(mode,cm)
    status='COVERED'
    while stack:
        if meter.used==cap:
            status='BUDGET'
            break
        name,path,X=stack[-1]
        ch=cm[name]
        meter.visit()
        row={'chart':name,'path':path}
        tag,Y=classify(ch,X,toy,False,certs)
        if tag is None and eligible(ch,Y):
            center,updates,reason=newton(ch,Y,toy)
            row.update(seed=dict(center=center,updates=updates,reason=reason),trials=[],match=None)
            if center is not None:
                try:
                    row['match']=trials(ch,cm['A'],center,toy,False,certs,meter.visit,row['trials'])
                    tag=contained(ch,Y,certs)
                except Budget:
                    tag='HALT'
        row['tag']=tag or node_tag(ch,X,path)
        emit(row)
        totals.see(row)
        if row['tag'] in ('HALT','LIMIT'):
            status='BUDGET' if tag=='HALT' else 'UNRESOLVED'
            break
        advance(stack,row['tag'])
    result=totals.summary(mode,profile,stack,certs,status,cap)
    require(result['calls']==meter.used,'accounting')
    return result


def replay_leaf(ch,X,want,toy,certs,meter,limit,observe,initial):
    todo=[(X,0,initial)]
    while todo:
        box,depth,seen=todo.pop()
        if depth:
            meter.visit()
            seen,_=classify(ch,box,toy,True,certs)
            observe({'extra_depth':depth,'box':box,'decision':seen})
        if seen in ('NO','OUT') or (seen==want and want in certs): continue
        if depth>=limit or width(box)<=1: return False
        left,right=split(box)
        todo.extend([(right,depth+1,None),(left,depth+1,None)])
    return True


def check(mode,toy,cap,source,records,emit,profile=CFG,source_cap=None):
    cm=charts(profile)
    stack=forest(mode,cm)
    certs,totals,meter={},Totals(),Meter(cap)
    stated=CFG['production_cap'] if source_cap is None else source_cap
    original=Meter(stated)
    halted=None
    line=0
    scope=profile.get('scope_'+mode,'synthetic only')

    def result(status,reason=None):
        return dict(status=status,scope=scope,calls=meter.used,cap=cap,grade=CFG['grade'],
                    count=len(certs) if status=='VERIFIED' else None,reason=reason,
                    representatives=list(certs),source_rows=line,frontier=frontier(stack,[c for c,_,_ in forest(mode,cm)]))

    def charge():
        if original.used>=original.cap: raise EndOfSource
        original.visit()
        meter.visit()

    class EndOfSource(Exception):
        pass

    try:
        for row in records:
            require(stack and not halted and original.used<stated,'extra row')
            line+=1
            name,path,X=stack[-1]
            ch=cm[name]
            require((row['chart'],row['path'])==(name,path),'partition order')
            original.visit()
            meter.visit()
            seen,Y=classify(ch,X,toy,True,certs)
            tag=row['tag']
            expected={'chart':name,'path':path,'tag':tag}
            extra=[]
            if seen is None and eligible(ch,Y):
                seed=row['seed']
                center=seed['center']
                require(type(seed['updates']) is int and 0<=seed['updates']<=CFG['newton_max'],'updates')
                expected.update(seed=seed,trials=[],match=None)
                if center is None:
                    require(seed['reason'] in ('singular','invalid or outside','outside','distant'),'stop reason')
                else:
                    require(seed['reason']=='try' and seed['updates']>0 and near(center,Y)
                            and physical(tuple(map(exact,center)),ch,True),'seed location')
                    try:
                        expected['match']=trials(ch,cm['A'],center,toy,True,certs,charge,expected['trials'])
                        seen=contained(ch,Y,certs)
                    except EndOfSource:
                        halted='HALT'
            require(encode(expected)==encode(row),'unconfirmed certificate or discovery record')
            if halted:
                require(tag=='HALT','trial interruption')
            elif tag in ('SPLIT','LIMIT'):
                require(node_tag(ch,X,path)==tag,'depth or grid')
                if tag=='LIMIT': halted='LIMIT'
            else:
                require(tag in ('OUT','NO') or tag in certs,'unregistered tag')
                require(replay_leaf(ch,X,tag,toy,certs,meter,CFG['reader_extra_depth'],extra.append,seen),
                        'unconfirmed leaf')
            totals.see(row)
            emit({'chart':name,'path':path,'claim':tag,'decision':seen,'extra':extra,
                  'proofs':expected.get('trials',[]),'match':expected.get('match')})
            if not halted: advance(stack,tag)
        if halted=='LIMIT': status='UNRESOLVED'
        elif stack:
            require(original.used==stated,'missing subtree')
            status='BUDGET'
        else: status='COVERED'
        expected=totals.summary(mode,profile,stack,certs,status,stated)
        require(encode(expected)==encode(source),'source summary or frontier')
        require(expected['calls']==original.used,'decision mismatch')
        return result('VERIFIED' if status=='COVERED' else 'PARTIAL_VERIFIED')
    except Budget:
        return result('BUDGET','reader decision limit')
    except (Invalid,ValueError,TypeError,KeyError,IndexError,ArithmeticError) as e:
        return result('UNCONFIRMED',str(e))
