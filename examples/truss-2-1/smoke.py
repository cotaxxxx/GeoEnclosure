"""Synthetic polynomial fixture only. No production domain or truss evaluation."""
import json
import tempfile
from pathlib import Path
from xml.etree import ElementTree
from pc import compare, draw, read_rows, totals, check, sha
from subprocess import run

with tempfile.TemporaryDirectory() as work:
    folder = Path(work)
    ledger = folder/"toy.bin"
    for stage in ["solver","reader"]:
        out = folder/stage
        out.mkdir()
        result = run(["build/tests","fixture",stage,str(ledger),str(out)],capture_output=True,check=True)
        updates = json.loads(result.stdout)["newton_updates"]
        check((updates is None) == (stage=="reader"),"counter")
    check(sha(folder/"solver/cells.csv")==sha(folder/"reader/cells.csv"),"stream check")
    a = read_rows(folder/"reader/cells.csv",ledger.stat().st_size,2)
    check([r["k"] for r in a]==["2","1","0",""],"toy k and pending")
    b = [dict(r) for r in a]
    b[1].update(k="",state="D")
    b[3].update(k="1",state="C")
    check(compare(a,b)==dict(both=2,naive_only=1,geo_only=1,neither=0,conflicts=[]),"intersection")
    check(totals(a)["k_histogram"]=={"0":1,"1":1,"2":1},"histogram")
    draw(folder/"toy.svg","physical",[a,b],2)
    ElementTree.parse(folder/"toy.svg")
    b[0]["k"]="1"
    check(len(compare(a,b)["conflicts"])==1,"conflict")
    check(run(["build/primary"],capture_output=True).returncode!=0,"execution gate")
    check(run(["python3","-B","pc.py",str(folder/"bad"),"--judge-execution","0"*40],
              capture_output=True).returncode!=0 and not (folder/"bad").exists(),"wrapper gate")
    print("polynomial stream, index, zero count, overlap, conflicts, SVG, gates PASS")
