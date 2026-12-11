"""One operator-authorized research-PC stage per launch. No retries."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import re
import time
import mpmath
import numpy
from interval import CFG,ROOT
from io_record import digest,encode,manifest,read,save
from campaign import make,check
from entry import verify


def info(path,lines):
    return dict(sha256=digest(path),bytes=path.stat().st_size,lines=lines)


def run():
    p=argparse.ArgumentParser()
    p.add_argument('role',choices=['solver','reader'])
    p.add_argument('mode',choices=['naive','geo'])
    p.add_argument('out',type=Path)
    p.add_argument('--judge-execution',dest='approval',required=True)
    p.add_argument('--source',type=Path)
    a=p.parse_args()
    manifest('SHA256SUMS.txt')
    gate=verify()
    if gate['status']!='PASS': raise ValueError('stored entry gate')
    if (not re.fullmatch('[0-9a-f]{40}',a.approval) or
            a.approval in {CFG['request'],CFG['literature'],gate['code_commit'],'0'*40}):
        raise ValueError('supply separate Judge execution approval')
    if (a.role=='reader')!=(a.source is not None): raise ValueError('reader alone needs --source')
    ident={'approval':a.approval,'mode':a.mode,'role':a.role,'bundle':digest(ROOT/'SHA256SUMS.txt'),
           'satellites':CFG['satellites'],'scope':CFG['scope_'+a.mode],'grade':CFG['grade']}
    a.out.mkdir(exist_ok=False)
    save(a.out/'identity.json',ident)
    save(a.out/'environment.json',dict(python=platform.python_version(),platform=platform.platform(),
                                       mpmath=mpmath.__version__,numpy=numpy.__version__))
    cpu,wall=time.process_time_ns(),time.monotonic_ns()
    path=a.out/'ledger.jsonl.gz'
    lines=0
    report=ident.copy()
    try:
        with gzip.open(path,'xt',compresslevel=3) as out:
            def emit(row):
                nonlocal lines
                out.write(encode(row)+'\n')
                lines+=1
            if a.role=='solver':
                result=make(a.mode,False,CFG['production_cap'],emit)
            else:
                origin=read(a.source/'identity.json')
                if origin!={**ident,'role':'solver'}: raise ValueError('source identity mismatch')
                src=read(a.source/'result.json')
                if any(src[k]!=v for k,v in origin.items()): raise ValueError('source metadata mismatch')
                target=a.source/'ledger.jsonl.gz'
                if info(target,src['decision']['nodes'])!=src['ledger']:
                    raise ValueError('source ledger SHA-256, length or lines mismatch')
                report['source_ledger']=src['ledger']
                with gzip.open(target,'rt') as f:
                    result=check(a.mode,False,CFG['reader_cap'],src['decision'],
                                 (json.loads(s) for s in f),emit)
        report.update(status=result['status'],count=result['count'],decision=result)
    except (Exception,KeyboardInterrupt) as exc:
        report.update(status='INTERRUPTED' if isinstance(exc,KeyboardInterrupt) else 'UNCONFIRMED',
                      count=None,reason=repr(exc))
    if path.exists(): report['ledger']=info(path,lines)
    report.update(cpu_ns=time.process_time_ns()-cpu,wall_ns=time.monotonic_ns()-wall)
    save(a.out/'result.json',report)
    print(encode(report))
    return 0 if report['status'] in ('COVERED','VERIFIED','BUDGET','PARTIAL_VERIFIED','UNRESOLVED') else 2


if __name__=='__main__': raise SystemExit(run())
