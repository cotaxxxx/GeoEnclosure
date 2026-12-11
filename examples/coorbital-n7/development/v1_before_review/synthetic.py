"""Known N=3 and manufactured N=7 inputs; retain successes, stops and corruptions."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
import time
from unittest.mock import patch
from campaign import Meter,make,check,replay_leaf
from geometry import CHART
from interval import CFG,S
from io_record import encode,save


def run(dest):
    results={'status':'PASS','runs':{},'tamper':{},'reader_children':{}}; failures=[]
    def expect(condition,why):
        if not condition: failures.append(why)
    for family,toy,profile,caps,count in [('linear7',True,CFG,CFG['synthetic_caps'],1),
                                       ('newton3',False,CFG['synthetic_n3'],CFG['newton_synthetic_caps'],3)]:
        for mode in ('naive','geo'):
            for cap in caps:
                key=f'{family}_{mode}_{cap}'; rows=[]; reader_rows=[]; t=time.process_time_ns()
                producer=make(mode,toy,cap,rows.append,profile)
                # Low-budget source is still checked with a full reader allowance.
                reader=check(mode,toy,caps[-1],producer,rows,emit=reader_rows.append,profile=profile)
                record={'solver':producer,'reader':reader,'cpu_ns':time.process_time_ns()-t}
                results['runs'][key]=record
                save(dest/(key+'.json'),record)
                for suffix,data in [('producer',rows),('reader',reader_rows)]:
                    with gzip.GzipFile(filename=str(dest/(key+'_'+suffix+'.jsonl.gz')),mode='wb',mtime=0) as f:
                        for row in data: f.write((encode(row)+'\n').encode())
                print(key,producer['status'],producer['calls'],reader['status'],reader['calls'],flush=True)
                if cap==caps[0]:
                    expect(producer['status']=='BUDGET' and reader['status']=='PARTIAL_VERIFIED' and
                           producer['count'] is None and reader['count'] is None,key+' partial')
                    if reader['status']=='PARTIAL_VERIFIED':
                        claim=deepcopy(producer); claim['frontier']['initial_box_volume_fraction']=[0,1]
                        out=check(mode,toy,caps[-1],claim,rows,profile=profile)
                        results['tamper'][key+'_volume']=out
                        expect(out['status']=='UNCONFIRMED',key+' volume tamper')
                    continue
                expect(producer['status']=='COVERED' and reader['status']=='VERIFIED' and reader['count']==count,key+' full')
                if producer['status']!='COVERED': continue
                small=check(mode,toy,2,producer,rows,profile=profile)
                results['runs'][key+'_reader2']={'reader':small}
                expect(small['status']=='BUDGET',key+' reader budget')
                for mutation in ('count','class','missing','false_exclusion'):
                    altered=deepcopy(rows); claim=deepcopy(producer)
                    k=next(i for i,r in enumerate(altered) if r.get('tag')=='R')
                    if mutation=='count': claim['count']=count+1
                    elif mutation=='missing': del altered[k]
                    elif mutation=='class':
                        # Change every R leaf so a true root-containing leaf is necessarily affected.
                        for row in altered:
                            if row.get('tag')=='R': row['tag']='B' if family=='newton3' else 'unregistered'
                        claim['nodes']=dict(Counter(r['tag'] for r in altered if r['kind']=='node'))
                    else:
                        for row in altered:
                            if row.get('tag')=='R': row['tag']='NO'
                        claim['nodes']=dict(Counter(r['tag'] for r in altered if r['kind']=='node'))
                    out=check(mode,toy,cap,claim,altered,profile=profile)
                    results['tamper'][key+'_'+mutation]=out
                    expect(out['status']=='UNCONFIRMED',key+' '+mutation)
    X=((0,S),)
    def children_ok(ch,box,*args): return None if box==X else 'NO'
    def right_open(ch,box,*args): return 'NO' if box[0][1]<=S//2 else None
    for key,fn in [('both',children_ok),('right_unresolved',right_open)]:
        meter=Meter(20)
        with patch('campaign.classify',fn): ok=replay_leaf(CHART['A'],X,'NO',True,{},meter,1)
        results['reader_children'][key]={'verified':ok,'calls':meter.used}
    expect(results['reader_children']['both']['verified'] and not results['reader_children']['right_unresolved']['verified'],
           'reader must certify both children')
    results['failures']=failures; results['status']='FAIL' if failures else 'PASS'
    save(dest/'results.json',results)
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('out',type=Path); a=p.parse_args(); a.out.mkdir(exist_ok=False)
    result=run(a.out); print(result['status'],result['failures'])
    raise SystemExit(0 if result['status']=='PASS' else 2)
