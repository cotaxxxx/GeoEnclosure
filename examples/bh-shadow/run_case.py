#!/usr/bin/env python3
"""Runner for the black-hole-shadow example (PLAN.md).  Dyadic boxes, breadth-first bisection,
one ledger line per leaf, decisions on kernel output in exact rationals.

  python3 -B run_case.py --problem A --budget 16384 OUT                 (artificial problems A, B)
  env --default-signal=INT python3 -B run_case.py --problem real \
        --bundle-commit SHA --judge-execution NAME OUT                  (research PC only)

The real problem (q = 0) is refused without --judge-execution, and its budget cannot be changed.
"""
import argparse
import collections
import ctypes
import gzip
import hashlib
import json
import math
import os
import shutil
import signal
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
NAIVE_REASONS = {1: "a_touches_zero", 2: "horizon_not_enclosed", 3: "side_undecided",
                 4: "horizon_value_not_positive", 5: "far_value_not_positive", 6: "scan_cap", 7: "scan_pattern",
                 8: "count_side_mismatch"}
GE_REASONS = {1: "horizon_not_enclosed"}
OPEN_KINDS = {"o": "OPEN_BUDGET", "x": "OPEN_DEPTH", "s": "OPEN_STOPPED"}
KIND_NAMES = {"I": "IN", "O": "OUT", "B": "BAND", **OPEN_KINDS}


class Plan:
    def __init__(self, path, problem):
        with open(path, encoding="utf-8") as f:
            self.raw = r = json.load(f)
        self.problem = problem
        spec = r["problem"] if problem == "real" else r["artificial"]["problems"][problem]
        self.q = Fr(spec["q"])
        self.artificial = problem != "real"
        assert self.artificial == (self.q != 0)
        rb = r["root_box"]
        self.root = ((Fr(rb["a_min"]), Fr(spec["a_max"])), tuple(Fr(v) for v in rb["alpha"]),
                     tuple(Fr(v) for v in rb["beta"]))
        self.beta_max = self.root[2][1]
        assert self.root[2][0] == 0
        self.eps = Fr(r["epsilon_band"])
        self.budget = r["budget_tests"]
        self.box_cap = r["tests_per_box_max"]
        self.level_max = r["level_max_per_dimension"]
        self.rfar = float(Fr(r["r_far"]))
        n, g = r["naive"], r["ge"]
        self.n_par = (n["side_lower_start_j_max"], n["side_halvings_max"])
        assert Fr(n["side_upper_start"]) == Fr(r["r_far"])
        self.n_dpar = (self.rfar, float(Fr(n["scan_piece_width_min"])), float(self.eps), float(Fr(n["band_margin"])))
        self.g_par = (g["float_bisection_steps"], g["bracket_doublings_max"])
        self.g_dpar = (float(Fr(g["witness_c3_factor"])), float(Fr(g["bracket_delta0_floor"])),
                       float(Fr(g["bracket_delta0_box_fraction"])))
        self.shift, self.gap_max = Fr(g["shift"]), Fr(g["close_gap_max"])
        assert self.shift == self.eps / 8 and self.gap_max == 5 * self.eps / 8
        self.versions = list(r["versions"])
        self.dims = {"naive": 3, "ge": 2}

    def bounds(self, dim, k, j):
        lo, hi = self.root[dim]
        w = hi - lo
        return lo + w * Fr(j, 1 << k), lo + w * Fr(j + 1, 1 << k)


def split(box):
    """The two children under the rule of PLAN.md section 4.  box = ((k, j), ...)."""
    i = min(range(len(box)), key=lambda t: (box[t][0], t))
    k, j = box[i]
    return [box[:i] + ((k + 1, 2 * j + b),) + box[i + 1:] for b in (0, 1)]


def sqrt_down(x):
    """Largest binary64 b >= 0 with b^2 <= x (x a non-negative rational)."""
    b = math.sqrt(float(x))
    while Fr(b) ** 2 > x:
        b = math.nextafter(b, 0.0)
    while Fr(math.nextafter(b, math.inf)) ** 2 <= x:
        b = math.nextafter(b, math.inf)
    return b


def sqrt_up(x):
    """Smallest binary64 b >= 0 with b^2 >= x."""
    b = math.sqrt(float(x))
    while Fr(b) ** 2 < x:
        b = math.nextafter(b, math.inf)
    while b > 0.0 and Fr(math.nextafter(b, 0.0)) ** 2 >= x:
        b = math.nextafter(b, 0.0)
    return b


class Kernel:
    def __init__(self, path):
        self.lib = lib = ctypes.CDLL(path)
        lib.sk_env.restype = ctypes.c_int
        self.env = lib.sk_env()
        self.L8, self.D16, self.D2 = ctypes.c_long * 8, ctypes.c_double * 16, ctypes.c_double * 2
        for f in (lib.sk_naive, lib.sk_ge, lib.sk_op, lib.sk_fun):
            f.restype = ctypes.c_int

    def ge(self, plan, a, al):
        io, d = self.L8(), self.D16()
        self.lib.sk_ge(ctypes.c_double(float(plan.q)), self.D2(*a), self.D2(*al), (ctypes.c_long * 2)(*plan.g_par),
                       (ctypes.c_double * 3)(*plan.g_dpar), io, d)
        d = list(d)
        return {"returned": bool(io[0]), "reason": GE_REASONS.get(io[1]), "tests": io[2],
                "L": d[6] if io[3] else None, "U": d[4] if io[4] else None, "witness": d[5] if io[4] else None,
                "witness_index": io[5], "r_plus": d[0:2], "s": d[2:4], "bracket": d[7:9] if io[3] else None,
                "c1": d[9], "bracket_upper": d[10] if io[3] else None}

    def naive(self, plan, a, al, be, cap):
        io, d = self.L8(), self.D16()
        res = self.lib.sk_naive(ctypes.c_double(float(plan.q)), self.D2(*a), self.D2(*al), self.D2(*be),
                                (ctypes.c_long * 3)(cap, *plan.n_par), (ctypes.c_double * 4)(*plan.n_dpar), io, d)
        d = list(d)
        return {"kind": {0: None, 1: "I", 2: "O", 3: "B"}[res], "reason": NAIVE_REASONS.get(io[1]), "tests": io[2],
                "mismatch": bool(io[3]), "roots": io[4], "side": io[5], "eta": d[0:2], "witness": d[2],
                "bracket": d[3:5]}


def close_column(plan, r):
    """PLAN.md section 6, step 4.  Returns the leaves [(kind, beta_lo, beta_hi)] or None (bisect)."""
    if r["U"] is None:
        return None
    U = Fr(r["U"])
    bmax = float(plan.beta_max)
    if U + plan.shift < 0:
        return [("O", 0.0, bmax)]
    if r["L"] is None:
        return None
    L = Fr(r["L"])
    if U - L > plan.gap_max:
        return None
    b1sq, b2sq = L - plan.shift, U + plan.shift
    b1 = sqrt_down(b1sq) if b1sq > 0 else 0.0
    b2 = sqrt_up(b2sq)
    assert Fr(b2) ** 2 - Fr(b1) ** 2 <= plan.eps or b1 >= bmax
    if b1 >= bmax:
        return [("I", 0.0, bmax)]
    leaves = []
    if b1 > 0.0:
        leaves.append(("I", 0.0, b1))
    leaves.append(("B", b1, min(b2, bmax)))
    if b2 < bmax:
        leaves.append(("O", b2, bmax))
    return leaves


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
        self.nd = plan.dims[version]

    def fl(self, box):
        return [tuple(float(x) for x in self.plan.bounds(i, *box[i])) for i in range(self.nd)]

    def run(self, ledger_path):
        plan, nd = self.plan, self.nd
        t0 = time.process_time()
        queue = collections.deque([((0, 0),) * nd])
        used = attempts = nboxes = 0
        fails = collections.Counter()
        leaves = collections.Counter()
        level_hist = collections.Counter()
        vol = collections.Counter()
        mismatches = []
        stopped = out_of_budget = False
        bmax = plan.beta_max
        with ledger_writer(ledger_path) as led:
            def leaf(box, kind, blo, bhi, wit, tests):
                """blo, bhi: binary64 beta ends (ge) or None (naive: the beta cell of the box)."""
                row = [kind] + [v for kj in box for v in kj]
                if nd == 2:
                    row += [-1, 0, hx(blo), hx(bhi)]
                    frac = (Fr(bhi) - Fr(blo)) / bmax
                else:
                    lo, hi = plan.bounds(2, *box[2])
                    row += [hx(lo), hx(hi)]
                    frac = Fr(1, 1 << box[2][0])
                row += [hx(wit), tests]
                led.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
                leaves[KIND_NAMES[kind]] += 1
                vol[KIND_NAMES[kind]] += frac * Fr(1, 1 << (box[0][0] + box[1][0]))
                if kind in "IO":
                    level_hist[max(kj[0] for kj in box)] += 1

            def open_leaf(box, kind, tests):
                if nd == 2:
                    leaf(box, kind, 0.0, float(bmax), 0.0, tests)
                else:
                    leaf(box, kind, None, None, 0.0, tests)

            while queue:
                box = queue.popleft()
                if STOP["requested"]:
                    stopped = True
                if stopped or out_of_budget:
                    open_leaf(box, "s" if stopped else "o", 0)
                    continue
                left = self.budget - used
                if left <= 0:
                    out_of_budget = True
                    open_leaf(box, "o", 0)
                    continue
                cap = min(plan.box_cap, left)
                f = self.fl(box)
                attempts += 1
                nboxes += 1
                if nd == 2:
                    r = self.k.ge(plan, f[0], f[1])
                    used += r["tests"]
                    col = close_column(plan, r) if r["returned"] else None
                    if col is not None:
                        for kind, blo, bhi in col:
                            leaf(box, kind, blo, bhi, r["witness"], r["tests"])
                        continue
                    reason = r["reason"] or ("no_upper_bound" if r["U"] is None else
                                             "no_bracket" if r["L"] is None else "gap_too_wide")
                else:
                    r = self.k.naive(plan, f[0], f[1], f[2], cap)
                    used += r["tests"]
                    if r["mismatch"]:
                        mismatches.append({"box": [list(kj) for kj in box], "roots": r["roots"], "side": r["side"]})
                    if r["kind"] is not None:
                        leaf(box, r["kind"], None, None, r["witness"], r["tests"])
                        continue
                    reason = r["reason"]
                    if reason == "scan_cap" and cap < plan.box_cap:
                        out_of_budget = True
                        open_leaf(box, "o", r["tests"])
                        continue
                fails[reason] += 1
                if min(kj[0] for kj in box) >= plan.level_max:
                    open_leaf(box, "x", r["tests"])
                else:
                    queue.extend(split(box))
                if nboxes % 200000 == 0:
                    self.log(f"  {self.version}: {nboxes} boxes, {used} tests, queue {len(queue)}")
        nopen = sum(leaves[v] for v in OPEN_KINDS.values())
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
        names = ("IN", "OUT", "BAND", "OPEN_BUDGET", "OPEN_DEPTH", "OPEN_STOPPED")
        assert sum(vol.values()) == 1
        return {"status": status, "tests": used, "budget": self.budget, "boxes_read": attempts,
                "read_failures": dict(sorted(fails.items())), "leaves": {k: leaves[k] for k in names},
                "open_leaves": nopen, "volume_fraction": {k: str(vol[k]) for k in names},
                "volume_fraction_float": {k: float(vol[k]) for k in names},
                "read_volume_fraction_float": float(vol["IN"] + vol["OUT"]),
                "read_leaves_by_max_level": {str(k): v for k, v in sorted(level_hist.items())},
                "mismatch_count": len(mismatches), "mismatches": mismatches[:20],
                "cpu_s": round(time.process_time() - t0, 3)}


def read_ledger(path):
    with gzip.open(path, "rt") as f:
        for line in f:
            yield json.loads(line)


def centre_index(k, j, level):
    """Index at the given level of the cell that contains the centre of cell (k, j)."""
    return j >> (k - level) if level <= k else (2 * j + 1) << (level - k - 1)


def cross_version(plan, naive_path, ge_path):
    """PLAN.md section 4: naive IN/OUT leaves against the GeoEnclosure column that contains their centre."""
    cols = collections.defaultdict(list)
    for row in read_ledger(ge_path):
        if row[0] in "IOB":
            cols[tuple(row[1:5])].append((row[0], Fr(float.fromhex(row[7])), Fr(float.fromhex(row[8]))))
    compared = bad = not_found = 0
    examples = []
    for row in read_ledger(naive_path):
        if row[0] not in "IO":
            continue
        ka, ja, kl, jl = row[1:5]
        blo, bhi = Fr(float.fromhex(row[7])), Fr(float.fromhex(row[8]))
        col = None
        for k in range(0, plan.level_max + 1):
            for la, ll in ((k, k), (k + 1, k)):
                key = (la, centre_index(ka, ja, la), ll, centre_index(kl, jl, ll))
                if key in cols:
                    col = cols[key]
        if col is None:
            not_found += 1
            continue
        compared += 1
        for kind, clo, chi in col:
            if (row[0] == "I" and kind == "O" and bhi > clo) or (row[0] == "O" and kind == "I" and blo < chi):
                bad += 1
                if len(examples) < 10:
                    examples.append({"naive": row[:9], "column": [kind, str(clo), str(chi)]})
    return {"naive_leaves_compared": compared, "naive_leaves_without_closed_column": not_found,
            "pairs_not_consistent": bad, "examples": examples}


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
    ap.add_argument("--library", default=os.path.join(HERE, "build", "libshadow_kernel.so"))
    ap.add_argument("--versions", default="")
    ap.add_argument("--budget", type=int, default=None)
    ap.add_argument("--bundle-commit", default="")
    ap.add_argument("--judge-execution", default="")
    ap.add_argument("out")
    args = ap.parse_args()
    plan = Plan(args.inputs, args.problem)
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
        sys.exit(f"floating-point environment check failed: sk_env = {kernel.env}")
    os.makedirs(args.out)
    signal.signal(signal.SIGINT, request_stop)          # one SIGINT: finish the box, close the ledgers, PARTIAL
    logf = open(os.path.join(args.out, "run.log"), "w", encoding="utf-8")

    def log(msg):
        print(msg, flush=True)
        logf.write(msg + "\n")
        logf.flush()

    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    result = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "problem": args.problem, "q": str(plan.q),
              "artificial": plan.artificial, "versions": {}}
    for v in versions:
        log(f"{args.problem} / {v}: start (budget {budget})")
        res = Engine(plan, kernel, v, budget, log).run(os.path.join(args.out, f"LEDGER_{v}.jsonl.gz"))
        result["versions"][v] = res
        log(f"{args.problem} / {v}: {res['status']}, {res['tests']} tests, leaves {res['leaves']}")
    if "naive" in versions and "ge" in versions:
        cv = cross_version(plan, os.path.join(args.out, "LEDGER_naive.jsonl.gz"),
                           os.path.join(args.out, "LEDGER_ge.jsonl.gz"))
        result["cross_version"] = cv
        if cv["pairs_not_consistent"]:
            for v in ("naive", "ge"):
                if result["versions"][v]["status"] != "PARTIAL":
                    result["versions"][v]["status"] = "INCONSISTENT"
    result["table"] = [{"version": v, "status": r["status"], "tests": r["tests"], "in": r["leaves"]["IN"],
                        "out": r["leaves"]["OUT"], "band": r["leaves"]["BAND"], "open_leaves": r["open_leaves"],
                        "read_volume_fraction": r["read_volume_fraction_float"],
                        "band_volume_fraction": r["volume_fraction_float"]["BAND"]}
                       for v, r in result["versions"].items()]
    build = os.path.join(os.path.dirname(args.library), "BUILD.json")
    if os.path.isfile(build):
        shutil.copy(build, os.path.join(args.out, "BUILD.json"))
    shutil.copy(args.inputs, os.path.join(args.out, "INPUTS.json"))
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
