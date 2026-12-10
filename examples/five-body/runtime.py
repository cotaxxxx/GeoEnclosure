"""Run logging and immutable production input checks."""
import json
import time
from exact import CFG,ROOT,digest,save


def archive_run(out,identity,fn):
    out.mkdir(exist_ok=False)
    save(out/"identity.json",{**identity,"bundle_manifest":digest(ROOT/"SHA256SUMS.txt")})
    ledger=out/"ledger.jsonl"
    start=time.process_time_ns()
    with ledger.open("x",buffering=1) as f:
        def emit(row):
            f.write(json.dumps(row,sort_keys=True,allow_nan=False)+"\n")
        try:
            result=fn(emit)
        except KeyboardInterrupt:
            result={"status":"INTERRUPTED","reason":"SIGINT; inspect all completed ledger rows"}
        except Exception as exc:
            result={"status":"UNCONFIRMED","reason":str(exc),"exception":type(exc).__name__}
    result.update(cpu_ns=time.process_time_ns()-start,grade=CFG["grade"],ledger_sha256=digest(ledger))
    save(out/"result.json",result)
    print({k:v for k,v in result.items() if k!="tasks"})
    return result
