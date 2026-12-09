"""Post-registration tests. Every numerical kernel used here is manufactured."""
from copy import deepcopy
from fractions import Fraction as F
import json
import subprocess
import sys
from unittest.mock import patch
import run_readers
from tempfile import TemporaryDirectory
from pathlib import Path

from arithmetic import K, V, iv, bounds, unpack
from reader0 import original_bundle
from reader1 import MAX_CALLS, MAX_DEPTH, Replay, audit, coordinates
from reader_sources import ORIGINAL_MANIFEST, sha
from synthetic_campaign import artificial, Engine, cover

def rejects(fn, reason):
    try:
        fn()
    except ValueError as exc:
        assert reason in str(exc), str(exc)
        return
    raise AssertionError("accepted invalid certificate: " + reason)

def campaign():
    engine = Engine(artificial)
    rows = []
    result = cover(engine, rows.append)
    result["calls"] = engine.calls
    return rows, result

def extra_slope(rows, result):
    # Promote a true increasing leaf from the artificial parabola to RISING.
    # Enclose the same parabola with a manufactured width-proportional error.
    rows = deepcopy(rows)
    row = next(r for r in rows if r.get("tag") == "LOW" and
               F(1,4) < coordinates(r)[0] < coordinates(r)[1] < F(3,8))
    l, r = coordinates(row)
    row["tag"] = "RISING"
    factor = F(3,2)*(1-2*r)/(r-l)
    def loose(x, h, full):
        fields, stats = artificial(x, h, full)
        if full:
            error = factor*F(x.u-x.l, K)
            fields["tangent"] += bounds(-error, error)
        return fields, stats
    replay = Replay(loose)
    assert audit(replay, rows, result)["status"] == "VERIFIED"
    proof = next(p for p in replay.proofs if p["line"] == rows.index(row)+1)
    assert [(b["path"], b["status"]) for b in proof["boxes"]] == [
        ("", "SPLIT"), ("0", "PROVED"), ("1", "PROVED")]
    assert unpack(proof["margins"]["RISING"]).l > 0
    # A fabricated negative solver interval overlaps the reader's loose
    # parent, but the actual derivative on either child is strictly positive.
    row["tag"] = "FALLING"
    row["fields"]["tangent"] = ["-1/100", "-1/200"]
    bad = Replay(loose)
    rejects(lambda: audit(bad, rows, result), "strict condition impossible: FALLING")
    failed = bad.proofs[-1]
    assert failed["status"] == "UNCONFIRMED" and failed["boxes"][0]["status"] == "SPLIT"
    assert failed["boxes"][-1]["path"] == "0"
    return proof["boxes"][0]["X"]

def hull_and_controls(rows, result):
    def loose_curve(x, h, full):
        fields, stats = artificial(x, h, full)
        if full:
            # The true second derivative is -2. The original leaf cannot
            # certify concavity; elsewhere LOW can still pass unrefined.
            pad = F(3)*(F(x.u-x.l,K))/(F(15,16)-F(1,128))*64
            fields["curvature"] += bounds(-pad, pad)
        return fields, stats
    replay = Replay(loose_curve)
    assert audit(replay, rows, result)["status"] == "VERIFIED"
    cs = [p for p in replay.proofs if p["tag"] == "CONCAVE"]
    assert cs and all(len(p["boxes"]) == 3 and unpack(p["margins"]["CONCAVE"]).l>0 for p in cs)
    # Reader's c is independent; solver ranges are used only for overlap.
    forged = deepcopy(rows)
    for row in forged: row["c"] = "1"
    assert audit(Replay(artificial), forged, result)["status"] == "VERIFIED"
    forged[0]["h"] = ["0","0"]
    rejects(lambda: audit(Replay(artificial), forged, result), "disjoint graph")
    forged=deepcopy(rows);forged[0]["fields"]["mu"]=["3","3"]
    rejects(lambda: audit(Replay(artificial), forged, result), "disjoint mu")
    short=list(rows);del short[10]
    rejects(lambda: audit(Replay(artificial), short, result), "partition")

def limits_and_partial():
    def flat(x,h,full):
        f,st=artificial(x,h,full)
        if full:f["tangent"]=bounds(-1,1)
        return f,st
    def leaf(replay):
        l,r=F(1,4),F(3,4)
        _,f=replay.graph(l,r)
        replay.prove_leaf(1,l,r,"RISING",0,False,f)
    capped=Replay(flat); capped.calls=MAX_CALLS-1
    rejects(lambda: leaf(capped), "reader1 kernel call limit")
    assert capped.calls==MAX_CALLS
    flat_replay=Replay(flat)
    rejects(lambda: leaf(flat_replay), "subdivision depth limit")
    assert flat_replay.depth==MAX_DEPTH and flat_replay.proofs[-1]["status"]=="UNCONFIRMED"
    # Left half is strictly increasing, the right contains a zero. Confirming
    # the left alone must never prove the parent.
    def turns(x,h,full):
        f,st=artificial(x,h,full)
        if full:f["tangent"]=iv(F(5,8))-x
        return f,st
    one=Replay(turns)
    rejects(lambda: leaf(one), "subdivision depth limit")
    boxes=one.proofs[0]["boxes"]
    assert any(b["path"]=="0" and b["status"]=="PROVED" for b in boxes)
    assert one.proofs[0]["status"]=="UNCONFIRMED"
    # A strict zero margin is insufficient, and a wrong tag is not an invitation to split.
    zero=Replay(artificial);f=zero.graph(F(1,2),F(1,2))[1]
    rejects(lambda: zero.prove_leaf(1,F(1,2),F(1,2),"RISING",0,False,f),"strict condition impossible")
    rejects(lambda: zero.prove_leaf(1,F(1,2),F(1,2),"OTHER",0,False,f),"unknown leaf tag")

def baseline_identity():
    with original_bundle() as base:
        assert sha((base/"SHA256SUMS.txt").read_bytes())==ORIGINAL_MANIFEST
        assert (base/"reader.py").read_bytes()==Path(__file__).with_name("reader.py").read_bytes()
        subprocess.run([sys.executable,"-B",str(base/"synthetic_campaign.py")],cwd=base,check=True)
        # Exercise the original CLI's manifest/identity binding with synthetic
        # bytes. Only the injected integral is manufactured; main reads files.
        with TemporaryDirectory() as tmp:
            run=Path(tmp)
            rows,result=campaign()
            ledger=b"".join((json.dumps(r)+"\n").encode() for r in rows)
            (run/"ledger.jsonl").write_bytes(ledger)
            (run/"identity.json").write_text(json.dumps({"source_manifest": ORIGINAL_MANIFEST, "approval":"0"*40}))
            result["ledger_sha256"]=sha(ledger)
            (run/"result.json").write_text(json.dumps(result))
            cmd = ("import reader; from synthetic_campaign import artificial; "
                   "Replay=reader.Replay; reader.Replay=lambda:Replay(artificial); "
                   "raise SystemExit(reader.main())")
            report=run/"synthetic-comparison.json"
            subprocess.run([sys.executable,"-B","-c",cmd,str(run),str(report)],cwd=base,check=True,
                           stdout=subprocess.DEVNULL)
            assert json.loads(report.read_text())["status"]=="VERIFIED"

def paired_exit_two():
    # The expected nonzero exit from reader0 must not skip reader1. Stub only
    # the subprocesses; no real solver data or physical kernels are involved.
    with TemporaryDirectory() as tmp:
        inp, out = Path(tmp)/"synthetic-input", Path(tmp)/"reports"
        inp.mkdir()
        launched = []
        def pretend(cmd, **kwargs):
            if cmd[0] == "sha256sum":
                return subprocess.CompletedProcess(cmd, 0)
            name = Path(cmd[2]).stem
            launched.append(name)
            row = {"status":"VERIFIED"} if name == "reader1" else {
                "status":"UNCONFIRMED","reason":"reader did not certify RISING"}
            Path(cmd[-1]).write_text(json.dumps(row))
            return subprocess.CompletedProcess(cmd, 0 if name == "reader1" else 2)
        with patch.object(run_readers, "registered_inputs", return_value={}), \
             patch.object(run_readers.subprocess, "run", side_effect=pretend), \
             patch.object(sys, "argv", ["run_readers.py",str(inp),str(out)]):
            assert run_readers.main() == 0
        assert launched == ["reader0","reader1"]
        comparison=json.loads((out/"comparison.json").read_text())["readers"]
        assert comparison["reader0"]["exit_code"]==2 and comparison["reader1"]["exit_code"]==0

def main():
    rows,result=campaign()
    assert audit(Replay(artificial),rows,result)["status"]=="VERIFIED"
    x=extra_slope(rows,result)
    hull_and_controls(rows,result)
    limits_and_partial()
    baseline_identity()
    paired_exit_two()
    print(json.dumps({"synthetic":"PASS", "split_rising_X":x, "children_proved":2,
        "wrong_tag_after_split":"UNCONFIRMED", "concave_after_split":"VERIFIED",
        "one_child_only":"UNCONFIRMED","pair_after_reader0_exit_2":"PASS","depth_limit":MAX_DEPTH,"call_limit":MAX_CALLS}))

if __name__=="__main__":main()
