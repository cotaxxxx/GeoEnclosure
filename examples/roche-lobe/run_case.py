#!/usr/bin/env python3
"""Runner for the Roche-lobe example (PLAN.md).  Boxes in mu, classification in exact rationals,
breadth-first bisection, one ledger line per leaf.

  python3 -B run_case.py --problem A --case W --budget 16384 OUT          (artificial problems A, B)
  env --default-signal=INT python3 -B run_case.py --problem real --case W \
        --bundle-commit SHA --judge-execution NAME OUT                    (research PC only)

The real problem (q = 0) is refused without --judge-execution, and its budget cannot be changed.
"""
import argparse
import collections
import ctypes
import gzip
import hashlib
import json
import os
import shutil
import signal
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
NAIVE_REASONS = {1: "no_starting_point", 2: "fixed_start_no_sign", 3: "start_out_of_order", 4: "test_cap",
                 5: "value_undefined", 6: "difference_not_positive"}
GE_REASONS = {1: "start_t1_no_sign", 2: "start_s3_no_sign", 3: "start_t2_or_sigma_no_sign", 4: "test_cap",
              5: "lambda12_not_positive", 6: "psi3_not_positive", 7: "l23_not_positive", 8: "eps_not_enclosed"}


def icbrt_floor(n):
    """Largest integer r with r^3 <= n (n >= 0)."""
    if n < 2:
        return n
    r = 1 << ((n.bit_length() + 2) // 3)
    while True:
        s = (2 * r + n // (r * r)) // 3
        if s >= r:
            break
        r = s
    while r * r * r > n:
        r -= 1
    while (r + 1) ** 3 <= n:
        r += 1
    return r


def cbrt_lower(x, bits=60):
    """A rational not above the cube root of the rational x >= 0."""
    return Fr(icbrt_floor((x.numerator << (3 * bits)) // x.denominator), 1 << bits)


class Plan:
    def __init__(self, path, problem, case):
        with open(path, encoding="utf-8") as f:
            self.raw = json.load(f)
        r = self.raw
        self.problem, self.case = problem, case
        if problem == "real":
            self.q = Fr(r["problem"]["q"])
        else:
            self.q = Fr(r["artificial"]["problems"][problem]["q"])
        self.artificial = self.q != 0
        self.bands = [(Fr(a), Fr(b)) for a, b in r["cases"][case]["bands"]]
        self.root = (Fr(r["root_box"]["mu"][0]), Fr(r["root_box"]["mu"][1]))
        assert self.root == (Fr(0), Fr(1, 2))
        self.switch = Fr(r["form_switch"])
        self.cuts = sorted({p for band in self.bands for p in band if self.root[0] < p < self.root[1]} | {self.switch})
        self.budget = r["budget_tests"]
        self.box_cap = r["tests_per_parameter_box_max"]
        self.max_depth = r["max_depth"]
        self.p1, self.p2 = r["bracket"]["phase1_halvings_max"], r["bracket"]["phase2_halvings_per_side_max"]
        self.scan_j = r["naive"]["scan_j_max"]
        self.far = (float(Fr(r["naive"]["x_far_left"])), float(Fr(r["naive"]["x_far_right"])))
        g = r["ge"]
        self.start = [float(Fr(v)) for key in ("t1", "t2", "s3", "sigma") for v in g[key]]
        self.versions = list(r["versions"])
        self.variant = {v: (v, self.p2) for v in self.versions}          # name -> (base, phase-2 halvings)
        amend = os.path.join(os.path.dirname(os.path.abspath(path)), "AMENDMENT_1_INPUTS.json")
        self.amendment = None
        if os.path.isfile(amend):
            with open(amend, encoding="utf-8") as f:
                self.amendment = json.load(f)
            for name, spec in self.amendment["versions_added"].items():
                self.variant[name] = (spec["base"], spec["bracket_phase2_halvings_per_side_max"])
            self.versions = list(self.amendment["versions_to_run"])

    @staticmethod
    def bounds(box):
        k, i = box
        return Fr(i, 1 << (k + 1)), Fr(i + 1, 1 << (k + 1))

    def classify(self, box):
        """'BAND' | 'SPLIT' | 'READ'  (exact; not counted)."""
        lo, hi = self.bounds(box)
        if any(c <= lo and hi <= d for c, d in self.bands):
            return "BAND"
        if any(lo < p < hi for p in self.cuts):
            return "SPLIT"
        return "READ"

    def form(self, box):
        return 1 if self.bounds(box)[0] >= self.switch else 0


class Kernel:
    def __init__(self, path):
        self.lib = lib = ctypes.CDLL(path)
        lib.rb_env.restype = ctypes.c_int
        self.env = lib.rb_env()
        self.L8, self.D24 = ctypes.c_long * 8, ctypes.c_double * 24
        for f in (lib.rb_naive, lib.rb_ge, lib.rb_op, lib.rb_fun, lib.rb_eps):
            f.restype = ctypes.c_int

    def naive(self, plan, lo, hi, cap, p2=None):
        p2 = plan.p2 if p2 is None else p2
        io, do = self.L8(), self.D24()
        ok = self.lib.rb_naive(ctypes.c_double(float(plan.q)), (ctypes.c_double * 2)(lo, hi),
                               (ctypes.c_long * 4)(cap, plan.p1, p2, plan.scan_j),
                               (ctypes.c_double * 2)(*plan.far), io, do)
        d = list(do)
        return bool(ok), {"reason": NAIVE_REASONS.get(io[1]), "tests": io[2], "opposite": io[3], "not_positive": io[4],
                          "X": d[0:6], "D": d[6:12], "C": d[12:20]}

    def ge(self, plan, lo, hi, form, cap, p2=None):
        p2 = plan.p2 if p2 is None else p2
        io, do = self.L8(), self.D24()
        ok = self.lib.rb_ge(ctypes.c_double(float(plan.q)), (ctypes.c_double * 2)(lo, hi), form,
                            (ctypes.c_long * 3)(cap, plan.p1, p2), (ctypes.c_double * 8)(*plan.start), io, do)
        d = list(do)
        return bool(ok), {"reason": GE_REASONS.get(io[1]), "tests": io[2], "opposite": io[3], "form": "AB"[form],
                          "T1": d[0:2], "S3": d[2:4], "T2_or_Sigma": d[4:6], "l12": d[6], "L12_hi": d[7],
                          "l34": d[8], "u34": d[9], "l23": d[10], "s_tilde": d[11], "eps": d[12:14],
                          "Psi2_or_h": d[14:16], "eps_Psi3_trial": d[16:18]}


def hx(x):
    return float(x).hex()


def ledger_writer(path):
    return gzip.GzipFile(filename="", mode="wb", fileobj=open(path, "wb"), mtime=0)


STOP = {"requested": False}


def request_stop(signum, frame):
    STOP["requested"] = True


class Engine:
    def __init__(self, plan, kernel, version, budget, log):
        self.plan, self.k, self.version, self.budget, self.log = plan, kernel, version, budget, log
        self.base, self.p2 = plan.variant[version]

    def read(self, box, cap):
        lo, hi = (float(x) for x in self.plan.bounds(box))
        if self.base == "naive":
            ok, r = self.k.naive(self.plan, lo, hi, cap, self.p2)
            row = [hx(v) for v in r["D"]] if ok else None
        else:
            ok, r = self.k.ge(self.plan, lo, hi, self.plan.form(box), cap, self.p2)
            row = [r["form"], hx(r["l12"]), hx(r["l34"]), hx(r["u34"]), hx(r["l23"])] if ok else None
        return ok, r, row

    def run(self, ledger_path):
        plan = self.plan
        t0 = time.process_time()
        queue = collections.deque([(0, 0)])
        used = attempts = 0
        fails = collections.Counter()
        leaves = collections.Counter()
        depth_hist = collections.Counter()
        mismatches = []
        open_measure = band_measure = Fr(0)
        dec_lo_min = dec_hi_max = None
        stopped = out_of_budget = False
        nboxes = 0
        with ledger_writer(ledger_path) as led:
            def leaf(box, kind, *rest):
                nonlocal open_measure, band_measure, dec_lo_min, dec_hi_max
                led.write((json.dumps([box[0], box[1], kind, *rest], separators=(",", ":")) + "\n").encode())
                name = {"D": "DEC", "B": "BAND", "O": "OPEN_BUDGET", "X": "OPEN_DEPTH", "S": "OPEN_STOPPED"}[kind]
                leaves[name] += 1
                lo, hi = plan.bounds(box)
                if kind == "D":
                    depth_hist[box[0]] += 1
                    dec_lo_min = lo if dec_lo_min is None else min(dec_lo_min, lo)
                    dec_hi_max = hi if dec_hi_max is None else max(dec_hi_max, hi)
                elif kind == "B":
                    band_measure += hi - lo
                else:
                    open_measure += hi - lo

            while queue:
                box = queue.popleft()
                if STOP["requested"]:
                    stopped = True
                if stopped or out_of_budget:
                    leaf(box, "S" if stopped else "O", 0)
                    continue
                if True:
                    kind = plan.classify(box)
                    if kind == "BAND":
                        leaf(box, "B")
                        continue
                    if kind == "SPLIT":
                        queue.extend(((box[0] + 1, 2 * box[1]), (box[0] + 1, 2 * box[1] + 1)))
                        continue
                    left = self.budget - used
                    if left <= 0:
                        out_of_budget = True
                        leaf(box, "O", 0)
                        continue
                    cap = min(plan.box_cap, left)
                    ok, r, row = self.read(box, cap)
                    used += r["tests"]
                    attempts += 1
                    nboxes += 1
                    if r["opposite"]:
                        mismatches.append({"box": list(box), "bits": r["opposite"]})
                    if ok:
                        leaf(box, "D", r["tests"], *row)
                    else:
                        if r["reason"] == "test_cap" and cap < plan.box_cap:
                            out_of_budget = True
                            leaf(box, "O", r["tests"])
                            continue
                        fails[r["reason"]] += 1
                        if box[0] >= plan.max_depth:
                            leaf(box, "X", r["tests"])
                        else:
                            queue.extend(((box[0] + 1, 2 * box[1]), (box[0] + 1, 2 * box[1] + 1)))
                    if nboxes % 50000 == 0:
                        self.log(f"  {self.version}: {nboxes} boxes, {used} tests, queue {len(queue)}")
        nopen = leaves["OPEN_BUDGET"] + leaves["OPEN_DEPTH"] + leaves["OPEN_STOPPED"]
        if stopped:
            status = "PARTIAL"
        elif mismatches:
            status = "MISMATCH"
        elif leaves["OPEN_BUDGET"]:
            status = "BUDGET"
        elif leaves["OPEN_DEPTH"]:
            status = "UNRESOLVED"
        else:
            status = "COVERED"
        width = plan.root[1] - plan.root[0]
        return {"status": status, "tests": used, "budget": self.budget, "read_attempts": attempts,
                "read_failures": dict(sorted(fails.items())), "leaves": {k: leaves[k] for k in
                ("DEC", "BAND", "OPEN_BUDGET", "OPEN_DEPTH", "OPEN_STOPPED")}, "open_leaves": nopen,
                "dec_leaves_by_depth": {str(k): v for k, v in sorted(depth_hist.items())},
                "open_over_not_band": float(open_measure / (width - band_measure)) if width > band_measure else 0.0,
                "dec_mu_lower_end_min": None if dec_lo_min is None else str(dec_lo_min),
                "dec_mu_upper_end_max": None if dec_hi_max is None else str(dec_hi_max),
                "dec_mu_lower_end_min_float": None if dec_lo_min is None else float(dec_lo_min),
                "half_minus_dec_mu_upper_end_max_float": None if dec_hi_max is None else float(Fr(1, 2) - dec_hi_max),
                "mismatch_count": len(mismatches), "mismatches": mismatches[:20],
                "cpu_s": round(time.process_time() - t0, 3)}


def read_dec(path):
    out = []
    with gzip.open(path, "rt") as f:
        for line in f:
            row = json.loads(line)
            if row[2] == "D":
                lo, hi = Plan.bounds((row[0], row[1]))
                out.append((lo, hi, row[4:]))
    out.sort(key=lambda r: r[0])
    return out


def consistent(nrow, grow, c, d):
    """The three conditions of PLAN.md on the overlap [c, d] (exact rationals)."""
    D = [Fr(float.fromhex(v)) for v in nrow]
    form = grow[0]
    l12, l34, u34, l23 = (Fr(float.fromhex(v)) for v in grow[1:])
    a = D[1] >= c * l12
    b = not (D[5] < c * l34 or D[4] > d * u34)
    low = cbrt_lower(c) ** 2 * l23 if form == "A" else (1 - 2 * d) * l23
    e = D[3] >= low
    return a, b, e


def cross_version(out, case, plan, versions):
    """Every naive-type version against every GeoEnclosure-type version."""
    res = {}
    for a in versions:
        for b in versions:
            if plan.variant[a][0] == "naive" and plan.variant[b][0] == "ge":
                res[f"{a}|{b}"] = cross_pair(out, case, a, b)
    return res


def cross_pair(out, case, a, b):
    nv = read_dec(os.path.join(out, f"LEDGER_{case}_{a}.jsonl.gz"))
    ge = read_dec(os.path.join(out, f"LEDGER_{case}_{b}.jsonl.gz"))
    pairs = bad = 0
    examples = []
    j = 0
    for lo, hi, nrow in nv:
        while j < len(ge) and ge[j][1] <= lo and not (ge[j][0] == lo == hi):
            j += 1
        i = j
        while i < len(ge) and ge[i][0] < hi or (i < len(ge) and lo == hi and ge[i][0] <= lo):
            glo, ghi, grow = ge[i]
            c, d = max(lo, glo), min(hi, ghi)
            if c < d or (c == d and lo == hi):
                pairs += 1
                res = consistent(nrow, grow, c, d)
                if not all(res):
                    bad += 1
                    if len(examples) < 10:
                        examples.append({"overlap": [str(c), str(d)], "conditions": list(res)})
            i += 1
    return {"overlapping_dec_pairs": pairs, "pairs_not_consistent": bad, "examples": examples}


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(HERE, "PLAN_INPUTS.json"))
    ap.add_argument("--problem", required=True, help="real, or an artificial problem name")
    ap.add_argument("--case", required=True)
    ap.add_argument("--library", default=os.path.join(HERE, "build", "liblobe_kernel.so"))
    ap.add_argument("--versions", default="")
    ap.add_argument("--budget", type=int, default=None)
    ap.add_argument("--bundle-commit", default="")
    ap.add_argument("--judge-execution", default="")
    ap.add_argument("out")
    args = ap.parse_args()
    plan = Plan(args.inputs, args.problem, args.case)
    if not plan.artificial:
        if not args.judge_execution:
            sys.exit("refused: the real problem (q = 0) runs only with --judge-execution (research PC, after approval)")
        if args.budget is not None or args.versions:
            sys.exit("refused: budget and versions are fixed for the real problem")
    budget = args.budget if args.budget is not None else plan.budget
    versions = args.versions.split(",") if args.versions else plan.versions
    if os.path.exists(args.out):
        sys.exit(f"refused: {args.out} already exists")
    kernel = Kernel(args.library)
    if kernel.env != 15:
        sys.exit(f"floating-point environment check failed: rb_env = {kernel.env}")
    os.makedirs(args.out)
    signal.signal(signal.SIGINT, request_stop)          # one SIGINT: finish the box, close the ledgers, PARTIAL
    logf = open(os.path.join(args.out, "run.log"), "w", encoding="utf-8")

    def log(msg):
        print(msg, flush=True)
        logf.write(msg + "\n")
        logf.flush()

    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    result = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "problem": args.problem, "q": str(plan.q), "case": args.case,
              "artificial": plan.artificial, "versions": {}}
    for v in versions:
        log(f"{args.problem} / {args.case} / {v}: start (budget {budget})")
        res = Engine(plan, kernel, v, budget, log).run(os.path.join(args.out, f"LEDGER_{args.case}_{v}.jsonl.gz"))
        result["versions"][v] = res
        log(f"{args.problem} / {args.case} / {v}: {res['status']}, {res['tests']} tests, leaves {res['leaves']}")
    cv = cross_version(args.out, args.case, plan, versions)
    result["cross_version"] = cv
    for pair, c in cv.items():
        if c["pairs_not_consistent"]:
            for v in pair.split("|"):
                if result["versions"][v]["status"] != "PARTIAL":
                    result["versions"][v]["status"] = "INCONSISTENT"
    result["table"] = [{"version": v, "status": r["status"], "tests": r["tests"], "dec_leaves": r["leaves"]["DEC"],
                        "open_leaves": r["open_leaves"], "open_over_not_band": r["open_over_not_band"],
                        "dec_mu_lower_end_min": r["dec_mu_lower_end_min_float"],
                        "half_minus_dec_mu_upper_end_max": r["half_minus_dec_mu_upper_end_max_float"]}
                       for v, r in result["versions"].items()]
    build = os.path.join(os.path.dirname(args.library), "BUILD.json")
    if os.path.isfile(build):
        shutil.copy(build, os.path.join(args.out, "BUILD.json"))
    shutil.copy(args.inputs, os.path.join(args.out, "INPUTS.json"))
    if plan.amendment is not None:
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(args.inputs)), "AMENDMENT_1_INPUTS.json"),
                    os.path.join(args.out, "AMENDMENT_1_INPUTS.json"))
    run = {"schema": 1, "started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "argv": sys.argv[1:],
           "bundle_commit": args.bundle_commit, "judge_execution": args.judge_execution, "budget": budget,
           "versions": versions, "library_sha256": sha_file(args.library), "inputs_sha256": sha_file(args.inputs),
           "runner_sha256": sha_file(os.path.abspath(__file__)), "python": sys.version.split()[0]}
    for name, obj in (("RESULT.json", result), ("RUN.json", run)):
        with open(os.path.join(args.out, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=1)
            f.write("\n")
    logf.close()
    with open(os.path.join(args.out, "RESULT_SHA256SUMS.txt"), "w") as f:
        for name in sorted(os.listdir(args.out)):
            if name != "RESULT_SHA256SUMS.txt":
                f.write(f"{sha_file(os.path.join(args.out, name))}  {name}\n")
    print(json.dumps(result["table"], indent=1))


if __name__ == "__main__":
    main()
