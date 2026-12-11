"""Measure once after the code commit. Verify assesses stored evidence only."""
import argparse
from fractions import Fraction
import json
import platform
import re
import time
import numpy
import mpmath
from mpmath import iv
from interval import CFG,ROOT,S,exact,outward,tick
from geometry import charts,lift,physical
from certify import kraw
from forces import values
from io_record import digest,manifest,read,save


OUT=ROOT/'entry_results'
CM=charts()
CASES=['theta_a']+['regular_'+c for c in CM]+['probe_'+c for c in CFG['probes']]


def regular(ch):
    if ch.name=='E':
        return [Fraction(2*i+1,2*ch.N) for i in range(ch.n)]
    return [Fraction(i,ch.N) for i in range(1,ch.n+1)]


def observe(case,reader):
    if case=='theta_a':
        iv.dps=CFG['precision'][int(reader)]
        derivatives=[]
        for s in CFG['theta_a_radians']:
            q=Fraction(s)
            angle=iv.mpf(q.numerator)/q.denominator
            sn,cs=iv.sin(angle/2),iv.cos(angle/2)
            derivatives.append(outward(iv.cos(angle)+(1+cs**2)/(8*sn**3)))
        return {'radians':CFG['theta_a_radians'],'derivatives':derivatives}
    task,name=case.split('_')
    ch=CM[name]
    if task=='regular':
        points=regular(ch)
        r=S>>CFG['entry_regular_radius_bits']
        X=tuple((tick(t)-r,tick(t)+r) for t in points)
        return dict(target=list(map(str,points)),X=X,physical=physical(X,ch,True),
                    kraw=kraw(ch,X,False,reader))
    spec=CFG['probes'][name]
    X=tuple(exact(tick(x)) for x in spec)
    base=lift(ch,X)
    return dict(turns=spec,physical=physical(X,ch,True) and physical(base,CM['A'],True),
                chart_force=values(ch,X,False,reader)[0],full_force=values(CM['A'],base,False,reader)[0])


def acceptable(case,row):
    if 'error' in row or not 0<=row['cpu_ns']<=CFG['entry_cpu_s']*10**9:
        return False
    if case=='theta_a':
        left,right=row['derivatives']
        return row['radians']==CFG['theta_a_radians'] and 0<left[0]<=left[1] and right[0]<=right[1]<0
    task,name=case.split('_')
    ch=CM[name]
    if not row['physical']: return False
    if task=='regular':
        if row['kraw'] is None: return False
        K,q=row['kraw']
        X=row['X']
        pts=regular(ch)
        r=S>>CFG['entry_regular_radius_bits']
        return (row['target']==list(map(str,pts)) and len(K)==len(X)==ch.n and 0<=q<S and
                all(a==tick(t)-r and b==tick(t)+r and a<t*S<b and a<c<=d<b
                    for (a,b),(c,d),t in zip(X,K,pts)))
    a,b=row['chart_force'],row['full_force']
    return (row['turns']==CFG['probes'][name] and len(a)==len(b)==ch.N and
            all(max(l,m)<=min(h,n) for (l,h),(m,n) in zip(a,b)) and
            all(any(l>0 or h<0 for l,h in f) for f in (a,b)))


def assess(data):
    checks={}
    for i in (0,1):
        for case in CASES:
            key=f'{i}/{case}'
            try: ok=acceptable(case,data['rows'][key])
            except (TypeError,KeyError,ValueError,IndexError): ok=False
            checks[key]='PASS' if ok else 'STOP'
    ok=all(x=='PASS' for x in checks.values()) and 0<=data['wall_ns']<=CFG['entry_wall_s']*10**9
    return dict(status='PASS' if ok else 'STOP',checks=checks,wall_ns=data['wall_ns'],
                grade=CFG['grade'],scope_geo=CFG['scope_geo'],code_commit=data['code_commit'])


def measure(commit):
    if not re.fullmatch('[0-9a-f]{40}',commit or ''): raise ValueError('code commit required')
    manifest('FROZEN.sha256')
    if read(ROOT/'synthetic_results/results.json')['status']!='PASS': raise ValueError('synthetic gate')
    OUT.mkdir(exist_ok=False)
    start=time.monotonic_ns()
    identity=dict(code_commit=commit,frozen_sha256=digest(ROOT/'FROZEN.sha256'),
                  python=platform.python_version(),mpmath=mpmath.__version__,numpy=numpy.__version__,
                  scale=S,satellites=CFG['satellites'])
    save(OUT/'identity.json',identity)
    rows={}
    with (OUT/'raw.jsonl').open('x') as f:
        for i in (0,1):
            for case in CASES:
                key=f'{i}/{case}'
                t=time.process_time_ns()
                try:
                    if time.monotonic_ns()-start>=CFG['entry_wall_s']*10**9:
                        raise TimeoutError('wall limit')
                    row=observe(case,bool(i))
                except Exception as exc:
                    row={'error':repr(exc)}
                row['cpu_ns']=time.process_time_ns()-t
                rows[key]=row
                print(json.dumps([key,row],allow_nan=False),file=f,flush=True)
    wall=time.monotonic_ns()-start
    summary=assess(dict(identity,rows=rows,wall_ns=wall))
    save(OUT/'elapsed.json',dict(wall_ns=wall,raw_sha256=digest(OUT/'raw.jsonl')))
    save(OUT/'summary.json',summary)
    return summary


def verify():
    manifest('FROZEN.sha256')
    identity=read(OUT/'identity.json')
    elapsed=read(OUT/'elapsed.json')
    if identity['frozen_sha256']!=digest(ROOT/'FROZEN.sha256') or elapsed['raw_sha256']!=digest(OUT/'raw.jsonl'):
        raise ValueError('entry integrity')
    pairs=[json.loads(s) for s in (OUT/'raw.jsonl').read_text().splitlines()]
    if [k for k,_ in pairs]!=[f'{i}/{c}' for i in (0,1) for c in CASES]:
        raise ValueError('entry sequence')
    result=assess(dict(identity,rows=dict(pairs),wall_ns=elapsed['wall_ns']))
    if result!=read(OUT/'summary.json'): raise ValueError('entry summary')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['measure','verify'])
    parser.add_argument('commit',nargs='?')
    args=parser.parse_args()
    result=measure(args.commit) if args.action=='measure' else verify()
    print(json.dumps(result,ensure_ascii=False))
    raise SystemExit(0 if result['status']=='PASS' else 2)
