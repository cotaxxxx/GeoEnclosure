#!/usr/bin/env python3
"""Artificial tests, end to end through the input file:
1. N=3 solver+reader+identify (subprocess, --inputs PLAN_INPUTS.json): 3 classes.
2. N=4 solver+reader+identify: 3 classes, not ambiguous.
3. Removing every certified box of one class changes the count (detection).
4. Duplicating a certified box does not change the count.
5. Dropping one ledger leaf breaks tree completeness (detection).
6. Centre-bug regression (regression_center_bug.py)."""
import gzip, json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r

def pipeline(N, tmp):
    outs = {}
    for name in ("solver", "reader"):
        outdir = os.path.join(tmp, f"{name}{N}")
        r = run([sys.executable, "-B", os.path.join(HERE, f"{name}.py"),
                 "--n", str(N), "--outdir", outdir])
        assert r.returncode == 0, (name, N, r.stdout, r.stderr)
        outs[name] = os.path.join(outdir, "result.json")
    out = os.path.join(tmp, f"id{N}.json")
    r = run([sys.executable, "-B", os.path.join(HERE, "identify.py"),
             "--n", str(N), "--inputs", os.path.join(HERE, "PLAN_INPUTS.json"),
             "--solver", outs["solver"], "--reader", outs["reader"], "--out", out])
    assert r.returncode == 0, (r.stdout, r.stderr)
    return json.load(open(out)), outs

def main():
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        for N in (3, 4):
            rep, outs = pipeline(N, tmp)
            t = rep["solver"]["classes"] == 3 and rep["reader"]["classes"] == 3 \
                and not rep["solver"]["ambiguous"] and not rep["reader"]["ambiguous"] \
                and rep["solver"]["residual_ok"] and rep["reader"]["residual_ok"]
            print(f"TEST pipeline N={N}: solver {rep['solver']['classes']} reader "
                  f"{rep['reader']['classes']} classes:", "PASS" if t else "FAIL")
            ok &= t
        # tamper tests on N=4 solver result
        rep, outs = pipeline(4, tmp)
        res = json.load(open(outs["solver"]))
        reps = rep["solver"]["representatives_deg"]
        # remove boxes whose polished gaps match first representative: use identify internals
        sys.path.insert(0, HERE)
        import numpy as np
        from identify import box_gaps, polish, canon_dist
        target = np.radians(reps[0]["gaps_deg"])
        kept = [b for b in res["certified_boxes"]
                if canon_dist(polish(4, box_gaps("solver", 4, b))[0], target) > 1e-6]
        res2 = dict(res); res2["certified_boxes"] = kept
        p2 = os.path.join(tmp, "tampered.json"); json.dump(res2, open(p2, "w"))
        r = run([sys.executable, "-B", os.path.join(HERE, "identify.py"), "--n", "4",
                 "--inputs", os.path.join(HERE, "PLAN_INPUTS.json"), "--solver", p2])
        t = json.loads(r.stdout)["solver"]["classes"] == 2
        print("TEST removed-class detection:", "PASS" if t else "FAIL"); ok &= t
        res3 = dict(res); res3["certified_boxes"] = res["certified_boxes"] + [res["certified_boxes"][0]]
        p3 = os.path.join(tmp, "dup.json"); json.dump(res3, open(p3, "w"))
        r = run([sys.executable, "-B", os.path.join(HERE, "identify.py"), "--n", "4",
                 "--inputs", os.path.join(HERE, "PLAN_INPUTS.json"), "--solver", p3])
        t = json.loads(r.stdout)["solver"]["classes"] == 3
        print("TEST duplicate-box invariance:", "PASS" if t else "FAIL"); ok &= t
        # ledger tree completeness, then drop a leaf
        ledger = os.path.join(os.path.dirname(outs["solver"]), "ledger.jsonl.gz")
        recs = [json.loads(l) for l in gzip.open(ledger, "rt")]
        def complete(recs):
            ids = {r["id"] for r in recs}
            parents = {r["parent"] for r in recs if r["parent"] >= 0}
            return parents <= ids and len(ids) == len(recs)
        t = complete(recs) and not complete(recs[:-1]) if recs[-1]["status"] != "bisected" else complete(recs)
        # drop a bisected record instead: its children lose their parent
        bis = [i for i, r in enumerate(recs) if r["status"] == "bisected"]
        t = complete(recs) and not complete(recs[:bis[0]] + recs[bis[0]+1:])
        print("TEST dropped-ledger-record detection:", "PASS" if t else "FAIL"); ok &= t
        # 7. box whose centre polishes to a root outside the box: detected
        import numpy as np
        sq = np.full(3, np.pi / 2)  # square gaps g1..g3, root of N=4
        fake = {"status": "covered", "decisions": 1, "undecided_count": 0,
                "undecided_volume_fraction": 0.0,
                "certified_boxes": [{"lo": (sq + 0.01).tolist(), "hi": (sq + 0.02).tolist()}]}
        pf = os.path.join(tmp, "outside.json"); json.dump(fake, open(pf, "w"))
        r = run([sys.executable, "-B", os.path.join(HERE, "identify.py"), "--n", "4",
                 "--inputs", os.path.join(HERE, "PLAN_INPUTS.json"), "--solver", pf])
        rep = json.loads(r.stdout)["solver"]
        t = r.returncode == 0 and rep["outside_box"] == 1 and rep["ambiguous"]
        print("TEST outside-box detection:", "PASS" if t else "FAIL"); ok &= t
        # 8. singular / colliding centre: counted, does not crash
        fake2 = {"status": "covered", "decisions": 1, "undecided_count": 0,
                 "undecided_volume_fraction": 0.0,
                 "certified_boxes": [{"lo": [2.09, 2.09, 2.09], "hi": [2.10, 2.10, 2.10]}]}
        pf2 = os.path.join(tmp, "singular.json"); json.dump(fake2, open(pf2, "w"))
        r = run([sys.executable, "-B", os.path.join(HERE, "identify.py"), "--n", "4",
                 "--inputs", os.path.join(HERE, "PLAN_INPUTS.json"), "--solver", pf2])
        rep = json.loads(r.stdout)["solver"] if r.returncode == 0 else {}
        t = r.returncode == 0 and rep.get("polish_failed", 0) >= 1 and rep.get("ambiguous")
        print("TEST singular-centre handling:", "PASS" if t else "FAIL"); ok &= t
    r = run([sys.executable, "-B", os.path.join(HERE, "regression_center_bug.py")])
    t = r.returncode == 0
    print("TEST centre-bug regression:", "PASS" if t else "FAIL", r.stdout.strip()[-120:])
    ok &= t
    print("ALL", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
