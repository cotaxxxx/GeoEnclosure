"""One preregistered N=7 measurement; verify only rereads saved observations."""
import argparse
from fractions import Fraction
import json
import platform
import re
import subprocess
import sys
import time
import mpmath
import numpy
from mpmath import iv
from interval import CFG,ROOT,S,exact,tick,outward
from geometry import CHART,affine,candidates,physical
from certify import witness,kraw
from forces import values
from io_record import digest,manifest,read,save

LABELS=[s['id'] for s in CFG['classes']]
CASES=LABELS+['theta_a','regular','probe']


def strict(data,X):
    return bool(data and 0<=data[1]<S and len(data[0])==len(X) and
                all(a<c<=d<b for (a,b),(c,d) in zip(X,data[0])))


def observe(case,reader):
    if case in LABELS:
        center=dict(candidates(False))[case]; trials=[]
        for bits in CFG['radius_bits']:
            v=witness(case,center,bits,False,reader)
            trials.append({'bits':bits,'value':v})
            if v: break
        return {'trials':trials}
    if case=='theta_a':
        iv.dps=CFG['precision'][int(reader)]; endpoints=[]
        for t in CFG['theta_a_radians']:
            q=Fraction(t); theta=iv.mpf(q.numerator)/q.denominator
            s,c=iv.sin(theta/2),iv.cos(theta/2)
            endpoints.append(outward(iv.cos(theta)+(1+c**2)/(8*s**3)))
        return {'radians':CFG['theta_a_radians'],'derivative_endpoints':endpoints}
    if case=='regular':
        result={}; radius=S>>CFG['entry_regular_radius_bits']
        for name in ('A','O'):
            ch=CHART[name]; target=[Fraction(i,7) for i in range(1,ch.n+1)]
            X=tuple((tick(t)-radius,tick(t)+radius) for t in target)
            result[name]={'X':X,'kraw':kraw(ch,X,False,reader),
                          'whole_physical':physical(X,ch,True),
                          'exact_regular_in_box':all(Fraction(a,S)<t<Fraction(b,S) for (a,b),t in zip(X,target))}
        return result
    spec=CFG['probes'][0]; ch=CHART[spec['chart']]
    X=tuple(exact(tick(t)) for t in spec['turns'])
    F,_=values(ch,X,False,reader)
    positions=[affine(f,X)[0] for f in ch.pos]
    full,_=values(CHART['A'],tuple(exact(x-positions[0]) for x in positions[1:]),False,reader)
    return {'chart_force':F,'full_force':full}


def assess(rows,wall):
    checks=[]
    for r in (0,1):
        gaps=[]
        for case in CASES:
            try:
                row=rows[str(r)+'/'+case]
                if row.get('error'): raise ValueError(row['error'])
                if row['cpu_ns']>CFG['entry_cpu_s']*10**9: raise ValueError('CPU upper')
                if case in LABELS:
                    data=row['trials'][-1]['value']
                    if not data or data['id']!=case or not strict((data['K'],data['q']),data['X']):
                        raise ValueError('root witness')
                    gaps.append(data['max_gap'])
                elif case=='theta_a':
                    left,right=row['derivative_endpoints']
                    if row['radians']!=CFG['theta_a_radians'] or not(left[0]>0 and right[1]<0):
                        raise ValueError('theta_a bracket')
                elif case=='regular':
                    if not all(row[n]['whole_physical'] and row[n]['exact_regular_in_box'] and
                               strict(row[n]['kraw'],row[n]['X']) for n in ('A','O')):
                        raise ValueError('regular root in both charts')
                else:
                    a,b=row['chart_force'],row['full_force']
                    if len(a)!=7 or len(b)!=7 or not all(max(l,m)<=min(h,n) for (l,h),(m,n) in zip(a,b)):
                        raise ValueError('inconsistent force')
                    if not all(any(l>0 or h<0 for l,h in f) for f in (a,b)): raise ValueError('undecided sign')
                checks.append([r,case,'PASS'])
            except (TypeError,ValueError,KeyError,IndexError) as exc:
                checks.append([r,case,'STOP '+str(exc)])
        gaps.sort()
        checks.append([r,'separation','PASS' if len(gaps)==5 and all(a[1]<b[0] for a,b in zip(gaps,gaps[1:])) else 'STOP'])
    ok=all(r[-1]=='PASS' for r in checks) and wall<=CFG['entry_wall_s']*10**9
    return {'status':'PASS' if ok else 'STOP','checks':checks,'wall_ns':wall,'grade':CFG['grade']}


def measure(commit):
    if not re.fullmatch('[0-9a-f]{40}',commit or ''): raise ValueError('code commit required')
    manifest('FROZEN.sha256'); out=ROOT/'entry_results'; out.mkdir(exist_ok=False)
    save(out/'identity.json',{'code_commit':commit,'frozen_sha256':digest(ROOT/'FROZEN.sha256'),
         'python':platform.python_version(),'mpmath':mpmath.__version__,'numpy':numpy.__version__})
    start=time.monotonic_ns(); rows={}
    for r in (0,1):
        for case in CASES:
            key=str(r)+'/'+case
            remaining=CFG['entry_wall_s']-(time.monotonic_ns()-start)*1e-9
            row={'error':'wall upper; not started'}
            if remaining>0:
                try:
                    p=subprocess.run(['env','--default-signal=INT',sys.executable,'-B',str(ROOT/'entry.py'),
                                      'worker',str(r),case],capture_output=True,text=True,timeout=remaining)
                    row=json.loads(p.stdout) if p.returncode==0 else {'error':p.stderr,'exit':p.returncode}
                except subprocess.TimeoutExpired: row={'error':'wall upper'}
            rows[key]=row; save(out/(str(r)+'_'+case+'.json'),row)
    wall=time.monotonic_ns()-start; save(out/'elapsed.json',{'wall_ns':wall})
    result=assess(rows,wall); save(out/'summary.json',result)
    return result


def verify():
    manifest('FROZEN.sha256'); out=ROOT/'entry_results'
    if read(out/'identity.json')['frozen_sha256']!=digest(ROOT/'FROZEN.sha256'): raise ValueError('identity mismatch')
    rows={str(r)+'/'+c:read(out/(str(r)+'_'+c+'.json')) for r in (0,1) for c in CASES}
    result=assess(rows,read(out/'elapsed.json')['wall_ns'])
    if result!=read(out/'summary.json'): raise ValueError('summary mismatch')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['measure','worker','verify']); p.add_argument('args',nargs='*')
    a=p.parse_args()
    if a.action=='worker':
        r,case=a.args; t=time.process_time_ns()
        try: o=observe(case,bool(int(r)))
        except Exception as exc: o={'error':repr(exc)}
        o['cpu_ns']=time.process_time_ns()-t; print(json.dumps(o))
    else:
        o=measure(a.args[0]) if a.action=='measure' else verify()
        print(json.dumps(o)); raise SystemExit(0 if o['status']=='PASS' else 2)
