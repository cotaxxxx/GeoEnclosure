"""Sequential, once-only research-PC stages; reader never launches the solver."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import re
import time
from interval import CFG,ROOT
from io_record import digest,encode,manifest,read,save
from campaign import make,check
from entry import verify


def run():
    p=argparse.ArgumentParser(); p.add_argument('role',choices=['solver','reader']); p.add_argument('mode',choices=['naive','geo'])
    p.add_argument('out',type=Path); p.add_argument('--judge-execution','--execution-approval',dest='approval',required=True)
    p.add_argument('--source',type=Path); a=p.parse_args()
    if not re.fullmatch('[0-9a-f]{40}',a.approval) or a.approval==CFG['request']:
        raise ValueError('supply the separate execution ruling')
    if (a.role=='reader')!=(a.source is not None): raise ValueError('supply --source only for reader')
    manifest('SHA256SUMS.txt')
    if verify()['status']!='PASS': raise ValueError('stored entry gate')
    a.out.mkdir(exist_ok=False)
    ident={'approval':a.approval,'mode':a.mode,'role':a.role,'bundle':digest(ROOT/'SHA256SUMS.txt')}
    save(a.out/'identity.json',ident)
    save(a.out/'environment.json',{'python':platform.python_version(),'platform':platform.platform()})
    cpu,wall=time.process_time_ns(),time.monotonic_ns()
    try:
        if a.role=='solver':
            target=a.out/'ledger.jsonl.gz'
            with gzip.open(target,'xt',compresslevel=3) as f:
                result=make(a.mode,False,CFG['production_cap'],lambda row:f.write(encode(row)+'\n'))
            result['ledger_sha256']=digest(target)
        else:
            origin=read(a.source/'identity.json')
            if origin!={**ident,'role':'solver'}: raise ValueError('source belongs to another campaign')
            source=read(a.source/'result.json'); target=a.source/'ledger.jsonl.gz'
            if digest(target)!=source['ledger_sha256']: raise ValueError('source ledger SHA-256 mismatch')
            audit=a.out/'reader.jsonl.gz'
            with gzip.open(target,'rt') as f,gzip.open(audit,'xt',compresslevel=3) as g:
                result=check(a.mode,False,CFG['reader_cap'],source,(json.loads(s) for s in f),
                             emit=lambda row:g.write(encode(row)+'\n'))
            result['reader_ledger_sha256']=digest(audit); result['source_ledger_sha256']=source['ledger_sha256']
    except (Exception,KeyboardInterrupt) as exc:
        result={'status':'INTERRUPTED' if isinstance(exc,KeyboardInterrupt) else 'UNCONFIRMED','reason':repr(exc)}
    result.update(cpu_ns=time.process_time_ns()-cpu,wall_ns=time.monotonic_ns()-wall,grade=CFG['grade'])
    save(a.out/'result.json',result); print(encode(result))
    return 0 if result['status'] in ('COVERED','VERIFIED','BUDGET','PARTIAL_VERIFIED') else 2


if __name__=='__main__': raise SystemExit(run())
