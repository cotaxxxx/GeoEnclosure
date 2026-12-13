"""Only toy streams, their summaries and negative checks. No production run."""
import json
import tempfile
from pathlib import Path
from subprocess import run
from xml.etree import ElementTree
from pc import (PAIRS, PLAN, SETTINGS, check, check_counts, comparisons, draw,
                read_rows, sha, totals)
from entry import rational, PLAN as ENTRY_PLAN
from decimal import Decimal


def fixture(folder, setting):
    ledger = folder/(setting+".bin")
    for stage in ("solver","reader"):
        out = folder/(setting+"_"+stage)
        out.mkdir()
        result = run(["build/tests","fixture",stage,str(ledger),str(out),setting],
                     capture_output=True,check=True)
        updates = json.loads(result.stdout)["newton_updates"]
        check((updates is None) == (stage=="reader"),"counter")
    check(ledger.read_bytes()[:8]==b"TOY21v2"+setting[0].encode(),"toy header")
    check(sha(folder/(setting+"_solver/cells.csv"))==sha(out/"cells.csv"),"stream check")
    rows = read_rows(out/"cells.csv",ledger.stat().st_size,2)
    check([r["k"] for r in rows]==["2","1","0",""],"toy k and pending")
    check(totals(rows)["k_histogram"]=={"0":1,"1":1,"2":1},"histogram")
    return rows


def overlap_checks(panels):
    comps = comparisons(panels)
    check_counts(comps)
    for pair in comps.values():
        check(pair["both"]==3 and pair["neither"]==1, "counted zero or undecided")
    for key in ("nodes_saved","counted_change"):
        check(comps["a"][key]+comps["b_given_a"][key]==comps["overall"][key],key)
    # Fabricated rows only. Test both directions and a conflict isolated to
    # each pair, including naive vs geo when domain is undecided.
    for key,(x,y) in PAIRS.items():
        p = {name:[dict(row) for row in rows] for name,rows in panels.items()}
        p[x][1].update(k="",state="D")
        p[y][3].update(k="1",state="C")
        p[y][2].update(k="",state="N")
        pair = comparisons(p)[key]
        check((pair["both"],pair[x+"_only"],pair[y+"_only"],pair["neither"])==
              (1,1,2,0) and pair["counted_change"]==1, "overlap "+key)
        p[y][0]["k"]="1"
        other = next(k for k in p if k not in (x,y))
        p[other][0].update(k="",state="D")
        bad = comparisons(p)
        check([k for k,v in bad.items() if v["conflicts"]]==[key],"conflict attribution")
        try:
            check_counts(bad)
        except ValueError as exc:
            check(str(exc).endswith("withhold "+key),"wrong hold reason")
        else:
            raise ValueError("missed conflict "+key)


with tempfile.TemporaryDirectory() as work:
    folder = Path(work)
    check(ENTRY_PLAN==PLAN and rational(PLAN["entry"]["radius"])==Decimal(1)/16384, "entry radius")
    for p in PLAN["entry"]["formula_points"]+[PLAN["entry"]["p"]]:
        check(len(p)==2 and all(rational(v).is_finite() for v in p),"entry parsing")
    check(list(SETTINGS)==PLAN["settings"]==["naive","domain","geo"],"settings")
    check({k:list(v) for k,v in PAIRS.items()}==PLAN["comparisons"],"pairs")
    panels = {name:fixture(folder,name) for name in SETTINGS}
    other = folder/"wrong_header"
    other.mkdir()
    wrong = run(["build/tests","fixture","reader",str(folder/"domain.bin"),str(other),"geo"],
                capture_output=True)
    check(wrong.returncode!=0 and b"FAIL header" in wrong.stderr,"wrong header accepted")
    overlap_checks(panels)
    for region in ("physical","global"):
        path = folder/(region+".svg")
        draw(path,region,panels,2)
        root = ElementTree.parse(path).getroot()
        check(len(root.findall(".//{*}g"))==3,"panel count")
        check(all(name in "".join(root.itertext()) for name in
                  ("Naive","Domain only","GeoEnclosure")),"panel names")
    check(run(["build/primary"],capture_output=True).returncode!=0,"execution gate")
    for invalid in ("0"*40,PLAN["authority"],PLAN["old_execution"]):
        bad = run(["python3","-B","pc.py",str(folder/"bad"),"--judge-execution",invalid],
                  capture_output=True)
        check(bad.returncode!=0 and b"separate execution ruling required" in bad.stderr
              and not (folder/"bad").exists(),"wrapper gate")
    print("entry input parsing, plan, polynomial streams and indexes 3/3, wrong header rejected PASS")
    print("zero count, pending, overlaps, deltas, isolated conflict holds 3/3, SVG 2/2, gates PASS")
