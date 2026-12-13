"""Dig only. Serial production, write-once directory, no implicit resume."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time
from collections import Counter

REGIONS = ("physical", "global")
SETTINGS = ("naive", "domain", "geo")
PAIRS = {"a": ("naive", "domain"), "b_given_a": ("domain", "geo"), "overall": ("naive", "geo")}
REASONS = {"H":"support_clearance","S":"depth_support","L":"depth_strain",
           "D":"depth_other","N":"node_cap","Z":"unsplittable"}
PLAN = json.loads(Path("PLAN_INPUTS_V2.json").read_text())


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def save(path, obj):
    with path.open("x") as out:
        json.dump(obj, out, indent=2, ensure_ascii=False)
        out.write("\n")


def sha(path):
    with path.open("rb") as inp:
        return hashlib.file_digest(inp, "sha256").hexdigest()


def read_rows(path, ledger_length, n=64):
    with path.open(newline="") as inp:
        data = list(csv.DictReader(inp))
    check(len(data) == n*n, "cell count")
    offset = 8
    for number, row in enumerate(data):
        check((int(row["i"]),int(row["j"])) == (number%n,number//n), "cell order")
        check(row["state"] in {"C",*REASONS}, "state")
        check((row["state"] == "C" and row["k"].isdigit()) or
              (row["state"] != "C" and row["k"] == ""), "count outside completed cell")
        nodes, accepted = int(row["nodes"]), int(row["certificates"])
        check(1 <= nodes <= PLAN["max_nodes_per_cell"], "node budget")
        check(int(row["max_depth"]) <= PLAN["max_depth"], "depth budget")
        check(int(row["offset"]) == offset, "offset")
        offset += nodes + 34*accepted + 2
        check(int(row["end"]) == offset, "ledger size")
    check(offset == ledger_length, "trailing data")
    return data


def totals(rows):
    counts = Counter(r["k"] for r in rows if r["state"] == "C")
    reasons = Counter(REASONS[r["state"]] for r in rows if r["state"] != "C")
    sums = {k:sum(int(r[k]) for r in rows) for k in
            ["nodes","proposals","certificates","geometry","covered","force","krawczyk","splits"]}
    return dict(k_histogram=dict(sorted(counts.items(),key=lambda kv:int(kv[0]))),
                counted=counts.total(),undecided=reasons.total(),reasons=dict(reasons),**sums)


def compare(a, b, before, after):
    left, right = before+"_only", after+"_only"
    tally = Counter()
    clashes = []
    for x,y in zip(a,b,strict=True):
        check((x["i"],x["j"]) == (y["i"],y["j"]), "cell mismatch")
        if x["k"] and y["k"]:
            tally["both"] += 1
            if x["k"] != y["k"]:
                clashes.append([x["i"],x["j"],x["k"],y["k"]])
        elif x["k"]:
            tally[left] += 1
        elif y["k"]:
            tally[right] += 1
        else:
            tally["neither"] += 1
    return {k:tally[k] for k in ["both",left,right,"neither"]} | dict(
        before=before, after=after, conflicts=clashes,
        nodes_saved=sum(int(r["nodes"]) for r in a)-sum(int(r["nodes"]) for r in b),
        counted_change=tally[right]-tally[left])


def comparisons(panels):
    check(tuple(panels)==SETTINGS, "missing or reordered setting")
    return {key:compare(panels[x],panels[y],x,y) for key,(x,y) in PAIRS.items()}


def check_counts(comps):
    for key, pair in comps.items():
        check(not pair["conflicts"],"inconsistent counts, withhold "+key)


def draw(path, region, panels, n=64):
    # Each rectangle is exactly one closed cell at the registered resolution.
    check(tuple(panels)==SETTINGS, "map settings")
    keys = sorted({r["k"] for p in panels.values() for r in p if r["k"]},key=int)
    colors = ["#1d567d","#df8e2f","#279784","#a54e76","#76a3cb","#9b6828","#725baa","#9ca43c"]
    palette = {k:colors[i] if i<len(colors) else f"hsl({(137*i)%360},55%,45%)"
               for i,k in enumerate(keys)}
    palette[""] = "#dce1e6"
    maxima = PLAN["regions"][REGIONS.index(region)]["max_load"]
    height = 750 + 30*((len(keys))//6)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {632*len(panels)+16} {height}" font-family="sans-serif">',
           '<rect width="100%" height="100%" fill="white"/>']
    def label(x,y,s,size=16,align="middle"):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" fill="#192838">{s}</text>')
    label(46,37,f"2-1 v2   /   {region}   ·   {n} × {n} load cells   ·   DIAGNOSTIC_ONLY",23,"start")
    for panel, (setting, rows) in enumerate(panels.items()):
        left = 86+632*panel
        top, length = 105, 512
        step = length/n
        done = sum(bool(r["k"]) for r in rows)
        name = {"naive":"Naive", "domain":"Domain only", "geo":"GeoEnclosure"}[setting]
        label(left+length/2,80,f"{name}   ·   {done} of {n*n} counted",19)
        svg.append('<g shape-rendering="crispEdges">')
        for r in rows:
            x, y = left+step*int(r["i"]),top+step*(n-1-int(r["j"]))
            fill = palette[r["k"]]
            svg.append(f'<rect x="{x:g}" y="{y:g}" width="{step:g}" height="{step:g}" fill="{fill}"/>')
        svg.append('</g>')
        svg.append(f'<rect x="{left}" y="{top}" width="{length}" height="{length}" fill="none" stroke="#233547"/>')
        for i,sign in enumerate(("-","","+")):
            label(left+256*i,641,(sign+maxima[0]) if sign else "0",14)
            label(left-9,top+length-256*i+5,(sign+maxima[1]) if sign else "0",14,"end")
        label(left+256,665,"Px")
        label(left-39,top+228,"Py")
    for i,(k,fill) in enumerate(palette.items()):
        x,y = 80+196*(i%6),695+30*(i//6)
        svg.append(f'<rect x="{x}" y="{y}" width="20" height="20" fill="{fill}"/>')
        label(x+28,y+16,"k = "+k if k else "undecided",16,"start")
    path.write_text("\n".join(svg+["</svg>"])+"\n")


def run_stage(mode,base,region,setting,approval):
    sub = base/mode
    sub.mkdir()
    ledger = base/"ledger.bin"
    start = time.monotonic_ns()
    with (sub/"progress.log").open("x") as log, (sub/"counters.json").open("x") as counters:
        subprocess.run(["build/primary",mode,region,setting,str(ledger),str(sub),
                        "--judge-execution",approval],check=True,stdout=counters,stderr=log)
    elapsed = (time.monotonic_ns()-start)/1e9
    idx = sub/"cells.csv"
    rows = read_rows(idx,ledger.stat().st_size)
    meta = dict(mode=mode,region=region,setting=setting,seconds=elapsed,
                ledger_bytes=ledger.stat().st_size,ledger_sha256=sha(ledger),
                cells_sha256=sha(idx),**json.loads((sub/"counters.json").read_text()),**totals(rows))
    for key in ("polar_certificates","face_certificates"):
        check(0 <= meta[key] <= meta["certificates"],key)
    save(sub/"summary.json",meta)
    return meta,rows


def run(out,approval):
    check(re.fullmatch("[0-9a-f]{40}",approval) and approval not in
          {PLAN["authority"],PLAN["old_execution"], PLAN["base"], PLAN["initial_result"],
           "8752558f4b0ad1d69345027016561f900d95879a","9ed9580bed85a36930bb83f796a808cad0d290be",
           "c9cd52c8c1015b1d5db9be511b0622d15347628e","0"*40}, "separate execution ruling required")
    check(tuple(PLAN["settings"])==SETTINGS and
          PLAN["comparisons"]=={k:list(v) for k,v in PAIRS.items()}, "plan settings")
    subprocess.run(["sha256sum","--quiet","-c","SHA256SUMS.txt"],check=True)
    subprocess.run(["sha256sum","--quiet","-c","FROZEN.sha256"],check=True)
    subprocess.run(["python3","-B","entry.py","verify"],check=True)
    out.mkdir(exist_ok=False)
    info = dict(grade="DIAGNOSTIC_ONLY",judge_execution=approval,
                prereg=PLAN["approval"],manifest=sha(Path("SHA256SUMS.txt")),
                binary=sha(Path("build/primary")),system=platform.platform(),python=platform.python_version(),
                compiler=subprocess.check_output(["g++","--version"],text=True).splitlines()[0],
                start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))
    save(out/"RUN.json",info)
    try:
        result = {}
        for region in REGIONS:
            result[region] = {}
            panels = {}
            for setting in SETTINGS:
                print(region,setting,flush=True)
                base = out/(region+"_"+setting)
                base.mkdir()
                s,_ = run_stage("solver",base,region,setting,approval)
                r,rows = run_stage("reader",base,region,setting,approval)
                for k in ("ledger_bytes","ledger_sha256","cells_sha256","polar_certificates","face_certificates"):
                    check(s[k] == r[k], "replay disagreement "+k)
                panels[setting] = rows
                result[region][setting] = {"solver":s,"reader":r}
            comp = comparisons(panels)
            save(out/(region+"_comparison.json"),comp)
            check_counts(comp)
            result[region]["comparison"] = comp
            draw(out/(region+"_map.svg"),region,panels)
        save(out/"RESULT.json",{"run":info,"regions":result,"status":"READ_BACK"})
    except BaseException as exc:
        save(out/"STOP.json",{"status":"HOLD","exception":repr(exc)})
        raise


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--judge-execution",required=True)
    args = parser.parse_args()
    os.environ["LC_ALL"]="C"
    run(args.out,args.judge_execution)
