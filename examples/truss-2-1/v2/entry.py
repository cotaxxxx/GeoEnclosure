"""One local entry after code freeze. verify reads records only."""
from decimal import Decimal as D, localcontext
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import subprocess
import sys

OUT = Path("entry_results")
RAW = OUT / "enclosures.json"
PLAN = json.loads(Path("PLAN_INPUTS_V2.json").read_text())


def check(ok, label):
    if not ok:
        raise ValueError(label)


def decimal_of(v):
    return D.from_float(v) if isinstance(v, float) else D(v)


def rational(s):
    v = Fraction(s)
    return D(v.numerator) / D(v.denominator)


def contains(pair, x):
    a, b = map(decimal_of, pair)
    return a.is_finite() and b.is_finite() and a <= x <= b


def verify():
    data = json.loads(RAW.read_text())
    with localcontext() as ctx:
        ctx.prec = 90
        plan = PLAN["entry"]
        h = rational(PLAN["height"])
        L = (1+h*h).sqrt()
        check(contains(data["L"], L), "L")
        check(0 <= data["q"] < 1 and (0 <= data["q_U"] < 1 or data["det_U_regular"] is True), "q")
        check(0 <= data["growth"] <= PLAN["discovery"]["expand_steps"], "growth")
        for axis in range(2):
            b, k, u = (data[s][axis] for s in ("B", "K", "U"))
            check(u[0] <= b[0] < k[0] <= k[1] < b[1] <= u[1], "strict inclusion")
            p0 = rational(plan["p"][axis])
            check(contains(k, p0), "exact apex in image")
            check(abs(decimal_of(b[1])-decimal_of(b[0])-2*rational(plan["radius"])) < D("1e-15"), "radius")
        refs = []
        check(plan["P"] == [0,0] and plan["p"] == [0,"1/5"] and rational(plan["radius"])==D(1)/16384, "entry spec")
        check(len(data["formula"]) == len(plan["formula_points"]), "rows")
        for row, ps in zip(data["formula"], plan["formula_points"], strict=True):
            x, y = map(rational, ps)
            check(all(contains(pair, p) for pair, p in zip(row["p"], (x, y), strict=True)), "input")
            left = ((x+1)**2 + y*y).sqrt()
            right = ((x-1)**2 + y*y).sqrt()
            # Direct derivative of the spring energy; no binary solver operations.
            fx = (left-L)*(x+1)/left + (right-L)*(x-1)/right
            fy = (left-L)*y/left + (right-L)*y/right
            for name in ("naive", "geo", "common"):
                check(contains(row[name][0], fx) and contains(row[name][1], fy), name)
            refs.append({"p":ps,"F":[str(fx),str(fy)]})
        return {"status":"PASS","scope":"entry only","apex_certificate":True,
                "decimal_digits":90,"formula_checks":len(refs)*3,
                "references":refs,"sha256":hashlib.sha256(RAW.read_bytes()).hexdigest()}


def main():
    if sys.argv[1:] == ["verify"]:
        expected = json.loads((OUT / "result.json").read_text())
        check(verify() == expected, "entry record changed")
        print("record check PASS")
        return
    check(sys.argv[1:] == ["measure"], "entry.py measure|verify")
    subprocess.run(["sha256sum", "--quiet", "-c", "FROZEN.sha256"], check=True)
    OUT.mkdir(exist_ok=False)
    try:
        with RAW.open("xb") as out, (OUT/"stderr.log").open("xb") as err:
            subprocess.run(["build/primary", "entry", PLAN["approval"]], stdout=out, stderr=err, check=True)
        result = verify()
    except Exception as exc:
        (OUT/"FAILED.txt").write_text(repr(exc)+"\n")
        raise
    (OUT/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result["status"], result["formula_checks"], "formula box checks")


if __name__ == "__main__":
    main()
