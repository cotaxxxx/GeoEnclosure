"""Extra synthetic-only checks for certificate cutoffs and streaming JSON records."""
import gzip
import json
from io import BytesIO
from unittest.mock import patch
from campaign import make,check
from geometry import charts
from interval import CFG,ROOT
from io_record import encode,save


def run():
    p=CFG['tests'][0]
    if p['model']!='linear': raise ValueError('linear smoke input required')
    dims={name:ch.n for name,ch in charts(p).items()}
    if dims!=CFG['charts']: raise ValueError('dimension mismatch')
    report={'dimensions':dims,'model':'linear','cutoffs':[]}
    for cap in [2,3,4]:
        rows=[]
        source=make('geo',True,cap,rows.append,p)
        compressed=gzip.compress((''.join(encode(row)+'\n' for row in rows)).encode(),mtime=0)
        with gzip.open(BytesIO(compressed),'rt') as stream, patch('campaign.newton',side_effect=AssertionError):
            result=check('geo',True,20,json.loads(encode(source)),(json.loads(s) for s in stream),
                         lambda r:None,p,cap)
        complete=cap>=len(dims)+1
        expected=('COVERED','VERIFIED',1) if complete else ('BUDGET','PARTIAL_VERIFIED',None)
        if (source['status'],result['status'],result['count'])!=expected:
            raise ValueError((source,result))
        report['cutoffs'].append(dict(cap=cap,solver=source,reader=result))
    report['status']='PASS'
    save(ROOT/'smoke_results.json',report)
    print(report['status'],dims)


if __name__=='__main__': run()
