"""Exercise discovery, duplicate classes, partial trees and hostile records."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import time
from unittest.mock import patch
from interval import CFG,ROOT,S
from geometry import charts
from campaign import Meter,make,check,replay_leaf
from io_record import encode,save


def run(dest):
    dest.mkdir(exist_ok=False)
    results={'runs':{},'reject':{},'children':{},'failures':[]}

    def expect(ok,key):
        if not ok: results['failures'].append(key)

    def keep(key,data):
        with gzip.GzipFile(filename=str(dest/(key+'.jsonl.gz')),mode='wb',mtime=0) as out:
            for row in data: out.write((encode(row)+'\n').encode())

    for profile in CFG['tests']:
        toy=profile['model']=='linear'
        for mode in ['naive','geo']:
            for cap in profile['caps']:
                key=f"{profile['model']}{profile['satellites']}_{mode}_{cap}"
                start=time.process_time_ns()
                rows,logs=[],[]
                solver=make(mode,toy,cap,rows.append,profile)
                rows=json.loads(encode(rows))
                def readback(claim=solver,data=rows,limit=CFG['test_reader_cap'],emit=lambda r:None):
                    return check(mode,toy,limit,claim,iter(data),emit,profile,cap)
                reader=readback(emit=logs.append)
                keep(key+'_producer',rows)
                keep(key+'_reader',logs)
                results['runs'][key]=dict(solver=solver,reader=reader,cpu_ns=time.process_time_ns()-start)
                print(key,solver['status'],solver['calls'],reader['status'],reader['count'],reader['reason'],flush=True)
                expect(solver['count'] is None,key+' premature count')
                if cap==profile['caps'][0]:
                    expect(solver['status']=='BUDGET' and reader['status']=='PARTIAL_VERIFIED'
                           and reader['count'] is None,key+' partial')
                    claim=deepcopy(solver)
                    next(iter(claim['frontier']['by_chart'].values()))['rectangle_fraction']=[-1,1]
                    out=readback(claim)
                    results['reject'][key+'_volume']=out['status']
                    expect(out['status']=='UNCONFIRMED',key+' volume')
                    continue
                expect(solver['status']=='COVERED' and reader['status']=='VERIFIED'
                       and reader['count']==profile['expected'] and solver['newton_calls']>0,key+' coverage')
                if solver['status']!='COVERED': continue
                out=readback(limit=1)
                expect(out['status']=='BUDGET' and out['count'] is None,key+' reader limit')
                results['reject'][key+'_reader_limit']=out['status']
                if toy and mode=='geo' and profile['satellites']%2==0:
                    for chart in ('V','E'):
                        labels={r['tag'] for r in rows if r['chart']==chart and r['tag'].startswith('C')}
                        expect(labels=={'C1'},key+' '+chart+' membership')
                    expect(solver['new']==1 and solver['representatives']==['C1'],key+' one class')
                if not toy:
                    expect(solver['same']>0,key+' certified duplicates')
                for change in ['count','wrong_class','missing','false_NO','proof','seed','duplicate']:
                    claim=deepcopy(solver)
                    data=deepcopy(rows)
                    if change=='count': claim['count']=profile['expected']+1
                    if change=='missing': del data[len(data)//2]
                    if change=='wrong_class' or change=='false_NO':
                        newtag='NO' if change=='false_NO' else 'C2'
                        for row in data:
                            if row['tag']=='C1': row['tag']=newtag
                        claim['tags'][newtag]=claim['tags'].get(newtag,0)+claim['tags'].pop('C1',0)
                    if change=='proof':
                        next(t['proof'] for r in data for t in r.get('trials',[]) if t['proof'])['q']+=1
                    if change=='seed':
                        next(r['seed'] for r in data if r.get('match'))['center'][0]+=S
                    if change=='duplicate':
                        next(r for r in data if r.get('match'))['match']=['same','C1']
                    out=readback(claim,data)
                    results['reject'][key+'_'+change]=out['status']
                    expect(out['status']=='UNCONFIRMED',key+' '+change)
    X=((0,S),)
    for case in ['both','only_left']:
        def fake(ch,box,*args):
            return ('NO' if case=='both' or box[0][1]<=S//2 else None,box)
        m=Meter(20)
        with patch('campaign.classify',fake):
            ok=replay_leaf(charts(CFG['tests'][1])['O'],X,'NO',True,{},m,1,lambda x:None,None)
        results['children'][case]={'accepted':ok,'child_visits':m.used}
        expect(ok==(case=='both') and m.used==2,case)
    results['status']='FAIL' if results['failures'] else 'PASS'
    save(dest/'results.json',results)
    print(results['status'],results['failures'])
    return results


if __name__=='__main__':
    raise SystemExit(0 if run(ROOT/'synthetic_results')['status']=='PASS' else 2)
