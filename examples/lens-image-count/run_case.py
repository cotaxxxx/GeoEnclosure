#!/usr/bin/env python3
"""Runner for the lens image-count example (naive version and GeoEnclosure version).

Follows PLAN.md and DERIVATION.md.  The classification of parameter boxes (band,
straddling, side of the boundaries) is exact rational arithmetic.  The image count
on a parameter box is read from outward-rounded binary64 enclosures in the kernel.

Usage:
    python3 -B run_case.py --inputs PLAN_INPUTS.json --case M \
        [--bundle-commit SHA --judge-execution ID] OUTPUT_DIRECTORY

Cases are looked up under "cases" and then under "artificial" in the inputs.
The lens problem itself, (u, v) = (1, 1), is refused unless --judge-execution is
given: it is run once, on the research PC, after the audit.  --budget is accepted
only for artificial problems (trial runs with small budgets).
"""
import argparse
import ctypes
import gzip
import hashlib
import io
import json
import os
import platform
import signal
import sys
import time
from collections import deque
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
DIRS = ("gamma", "y1", "y2")
KINDS = {"D": "DEC", "B": "BAND", "O": "OPEN_BUDGET", "X": "OPEN_DEPTH", "S": "OPEN_STOPPED"}
REASONS = {1: "U_arc_at_floor", 2: "rho_at_floor", 3: "tests_per_box_cap", 4: "kbox_failed", 5: "x_box_at_floor",
           6: "buffer", 7: "no_Z_arc", 8: "cannot_evaluate", 9: "inconsistent_labels"}
TABLE = {(True, True): 4, (False, True): 2, (True, False): 3, (False, False): 1}   # (inside astroid, inside cut)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def frs(x):
    return str(Fr(x))


def exact_float(x):
    f = float(x)
    assert Fr(f) == x, f"{x} is not a binary64 number"
    return f


def ledger_writer(path):
    """Text writer of a gzip file whose bytes depend only on the content (no name, no time in the header)."""
    raw = open(path, "wb")
    gz = gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0)
    text = io.TextIOWrapper(gz, encoding="utf-8", newline="\n")

    class Writer:
        def write(self, s):
            text.write(s)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            text.close()
            raw.close()

    return Writer()


class Plan:
    def __init__(self, path, case, budget=None):
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        self.raw, self.case = raw, case
        if case in raw.get("cases", {}):
            c = raw["cases"][case]
        elif case in raw.get("artificial", {}):
            c = raw["artificial"][case]
        else:
            sys.exit(f"unknown case {case}")
        prob = raw.get("problem", {})
        self.u, self.v = Fr(c.get("u", prob.get("u"))), Fr(c.get("v", prob.get("v")))
        self.artificial = (self.u, self.v) != (Fr(1), Fr(1))
        self.lo = [Fr(c["root_box"][d][0]) for d in DIRS]
        self.hi = [Fr(c["root_box"][d][1]) for d in DIRS]
        self.width = [h - l for l, h in zip(self.lo, self.hi)]
        assert self.width[0] > 0 and self.lo[1] >= 0 and self.lo[2] >= 0 and 0 < self.lo[0] and self.hi[0] < 1
        self.active = [j for j in range(3) if self.width[j] > 0]
        self.eta = Fr(c["eta"])
        assert 0 < self.eta < 1
        self.budget = int(raw["budget_tests"]) if budget is None else int(budget)
        self.box_cap = int(raw["tests_per_parameter_box_max"])
        self.dmax = [int(raw["max_depth"][d]) for d in DIRS]
        self.versions = list(raw["versions"])
        inner = raw["inner"]
        self.beta = Fr(inner["beta"])
        self.ge_level_max = int(inner["ge"]["level_max"])
        nv = inner["naive"]
        self.R = Fr(nv["x_half_width_R"])
        self.side_min = Fr(nv["side_min"])
        self.newton_max = int(nv["newton_max_iterations"])
        self.halvings_max = int(nv["kbox_radius_halvings_max"])
        self.literature = raw.get("classical", {}).get("literature_file")
        # kappa > 0 on the whole range (0.3), and the x square contains every image (Lemma R)
        kap = (self.u - self.v) + (self.u + self.v) * self.lo[0]
        assert kap > 0, "kappa must be positive on the gamma range"
        ymax2 = self.hi[1] ** 2 + self.hi[2] ** 2
        bound = (self.R * (1 - self.hi[0]) - max(self.u, self.v))
        assert bound > 0 and ymax2 < bound ** 2, "the x square does not contain r_max"
        for x in [self.u, self.v, self.beta, self.R, self.side_min] + self.lo + self.hi:
            exact_float(x)

    def bounds(self, box):
        """Exact end points of the box (k_g, i_g, k_1, i_1, k_2, i_2)."""
        out = []
        for j in range(3):
            k, i = box[2 * j], box[2 * j + 1]
            w = self.width[j]
            out.append(self.lo[j] + w * i / (1 << k))
            out.append(self.lo[j] + w * (i + 1) / (1 << k))
        return out

    def split_direction(self, box):
        """Largest relative width first; ties gamma, y1, y2; zero-width directions never.  None at the depth limit."""
        best = None
        for j in self.active:
            if box[2 * j] < self.dmax[j] and (best is None or box[2 * j] < box[2 * best]):
                best = j
        return best

    def children(self, box, j):
        a, b = list(box), list(box)
        a[2 * j] += 1; a[2 * j + 1] = 2 * box[2 * j + 1]
        b[2 * j] += 1; b[2 * j + 1] = 2 * box[2 * j + 1] + 1
        return tuple(a), tuple(b)

    def parent(self, box):
        """The box this one was split from (the split rule is a function of the depths only)."""
        best = None
        for j in self.active:
            if box[2 * j] > 0 and (best is None or box[2 * j] >= box[2 * best]):
                best = j
        if best is None:
            return None
        p = list(box)
        p[2 * best] -= 1; p[2 * best + 1] >>= 1
        return tuple(p)

    def volume(self, box):
        return Fr(1, 1 << sum(box[2 * j] for j in self.active))

    # ---- exact classification (DERIVATION 5.2, 5.3)
    def lamA_cmp(self, g, y1, y2, lam):
        """Sign of lambda_A - lam at a point (5.2)."""
        p, q = 1 - g, 1 + g
        K = lam * ((self.u - self.v) + (self.u + self.v) * g)
        a, b = q * y1, p * y2
        t1 = K * K - a * a - b * b
        t2 = t1 ** 3 - 27 * K * K * a * a * b * b
        if t1 > 0 and t2 > 0:
            return -1
        if t1 >= 0 and t2 == 0:
            return 0
        return 1

    def lamC_cmp(self, y1, y2, lam):
        """Sign of lambda_C - lam at a point (5.3)."""
        s = (self.v * y1) ** 2 + (self.u * y2) ** 2 - (lam * self.u * self.v) ** 2
        return (s > 0) - (s < 0)

    def classify(self, box):
        """('BAND', 'A' or 'C') | ('SPLIT',) | ('COUNT', inside astroid, inside cut)."""
        g0, g1, a0, a1, b0, b1 = self.bounds(box)
        eta = self.eta
        a_in = self.lamA_cmp(g0, a1, b1, 1) < 0
        a_out = self.lamA_cmp(g1, a0, b0, 1) > 0
        c_in = self.lamC_cmp(a1, b1, 1) < 0
        c_out = self.lamC_cmp(a0, b0, 1) > 0
        if self.lamA_cmp(g1, a0, b0, 1 - eta) > 0 and self.lamA_cmp(g0, a1, b1, 1 + eta) < 0:
            return ("BAND", "A")
        if self.lamC_cmp(a0, b0, 1 - eta) > 0 and self.lamC_cmp(a1, b1, 1 + eta) < 0:
            return ("BAND", "C")
        if not (a_in or a_out) or not (c_in or c_out):
            return ("SPLIT",)
        return ("COUNT", a_in, c_in)


class Kernel:
    def __init__(self, path):
        lib = ctypes.CDLL(os.path.abspath(path))
        self.lib = lib
        lib.lk_env.restype = ctypes.c_int
        lib.lk_init.restype = ctypes.c_int
        dp, ip = ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_int)
        lib.lk_ge.restype = ctypes.c_int
        lib.lk_ge.argtypes = [dp, dp, ctypes.c_double, ctypes.c_int, ctypes.c_int, ip, dp]
        lib.lk_naive.restype = ctypes.c_int
        lib.lk_naive.argtypes = [dp, dp, ctypes.c_double, ctypes.c_double, ctypes.c_int, ctypes.c_int, ctypes.c_int, ip, dp]
        self.env = lib.lk_env()
        self.table_ok = bool(lib.lk_init())
        self.iout = (ctypes.c_int * 64)()
        self.dout = (ctypes.c_double * 64)()
        self.par = (ctypes.c_double * 3)()
        self.box = (ctypes.c_double * 6)()

    def set_problem(self, plan):
        self.par[0], self.par[1], self.par[2] = float(plan.u), float(plan.v), float(plan.R)
        self.beta, self.side_min = float(plan.beta), float(plan.side_min)
        self.level_max, self.newton_max, self.halvings_max = plan.ge_level_max, plan.newton_max, plan.halvings_max

    def count(self, version, bounds, cap):
        """Inner search on one parameter box.  Returns (ok, record)."""
        for j in range(6):
            self.box[j] = bounds[j]
        io, do = self.iout, self.dout
        if version == "ge":
            ok = self.lib.lk_ge(self.par, self.box, self.beta, self.level_max, cap, io, do)
            rec = {"ok": bool(ok), "reason": io[1], "N": io[2], "N_Phi": io[3], "N_minus": io[4], "tests": io[5],
                   "deepest": io[6], "newton": 0,
                   "runs": [[io[16 + 3 * j], io[17 + 3 * j], io[18 + 3 * j]] for j in range(io[7])] if ok else [],
                   "dphi_min": do[0], "rho_min": do[1]}
        else:
            ok = self.lib.lk_naive(self.par, self.box, self.beta, self.side_min, self.newton_max,
                                   self.halvings_max, cap, io, do)
            rec = {"ok": bool(ok), "reason": io[1], "N": io[2], "tests": io[5], "deepest": io[6], "newton": io[8],
                   "by_lemma_R": io[10], "by_F": io[11], "krawczyk": io[12],
                   "kboxes": [[do[4 + 3 * j], do[5 + 3 * j], do[6 + 3 * j]] for j in range(io[7])] if ok else []}
        return bool(ok), rec


class Engine:
    def __init__(self, plan, kernel, version, log):
        self.plan, self.kernel, self.version, self.log = plan, kernel, version, log

    def run(self, ledger_path):
        p, ver = self.plan, self.version
        t_cpu, t_wall = time.process_time(), time.time()
        tests = newton = attempts = 0
        fails, counts = {}, {k: 0 for k in KINDS}
        byN, band_by = {}, {"A": 0, "C": 0}
        vol = {k: Fr(0) for k in KINDS}
        depth_max = [0, 0, 0]
        mismatches, inconsistent = [], []
        three_gamma_min, three_below_threshold = None, 0
        gstar = (2 * p.v - p.u) / (p.u + 2 * p.v)        # (4.3): the 3-image region exists iff gamma > gstar
        budget_out = stopped = False
        nboxes = 0
        queue = deque([(0, 0, 0, 0, 0, 0)])
        with ledger_writer(ledger_path) as f:
            def leaf(box, kind, *extra):
                counts[kind] += 1
                vol[kind] += p.volume(box)
                for j in range(3):
                    depth_max[j] = max(depth_max[j], box[2 * j])
                f.write(json.dumps(list(box) + [kind] + list(extra), separators=(",", ":")) + "\n")

            box = None
            try:
                while queue:
                    box = queue.popleft()
                    nboxes += 1
                    cls = p.classify(box)
                    if cls[0] == "BAND":
                        band_by[cls[1]] += 1
                        leaf(box, "B", cls[1]); box = None
                        continue
                    if cls[0] == "COUNT":
                        expected = TABLE[(cls[1], cls[2])]
                        left = p.budget - tests
                        if budget_out or left <= 0:
                            budget_out = True
                            leaf(box, "O"); box = None
                            continue
                        cap = min(p.box_cap, left)
                        bounds = [float(x) for x in p.bounds(box)]
                        ok, rec = self.kernel.count(ver, bounds, cap)
                        tests += rec["tests"]; newton += rec["newton"]; attempts += 1
                        if ok:
                            if ver == "ge":
                                extra = [rec["N"], rec["tests"], rec["N_Phi"], rec["N_minus"], rec["runs"]]
                            else:
                                extra = [rec["N"], rec["tests"], [[x.hex() for x in kb] for kb in rec["kboxes"]]]
                            leaf(box, "D", *extra)
                            byN[rec["N"]] = byN.get(rec["N"], 0) + 1
                            if rec["N"] != expected:
                                mismatches.append({"box": list(box), "N": rec["N"], "table": expected})
                            if rec["N"] == 3:
                                g_lo = p.bounds(box)[0]
                                if three_gamma_min is None or g_lo < three_gamma_min:
                                    three_gamma_min = g_lo
                                if g_lo <= gstar:
                                    three_below_threshold += 1
                            box = None
                            continue
                        reason = REASONS.get(rec["reason"], str(rec["reason"]))
                        if rec["reason"] == 3 and cap < p.box_cap:        # the budget ran out inside this box
                            budget_out = True
                            leaf(box, "O"); box = None
                            continue
                        fails[reason] = fails.get(reason, 0) + 1
                        if rec["reason"] == 9:
                            inconsistent.append({"box": list(box), "what": "impossible sequence of arc labels"})
                    j = p.split_direction(box)
                    if j is None:
                        leaf(box, "X"); box = None
                        continue
                    queue.extend(p.children(box, j))
                    box = None
                    if nboxes % 50000 == 0:
                        self.log(f"  {ver}: {nboxes} boxes, {tests} tests, queue {len(queue)}")
            except KeyboardInterrupt:
                stopped = True
                if box is not None:
                    leaf(box, "S")
                for box in queue:
                    leaf(box, "S")
        assert sum(vol.values()) == 1, "the leaves do not tile the root box"
        open_boxes = counts["O"] + counts["X"] + counts["S"]
        open_vol = vol["O"] + vol["X"] + vol["S"]
        claim_vol = 1 - vol["B"]
        res = {"version": ver, "tests": tests, "newton_evaluations": newton, "parameter_boxes_processed": nboxes,
               "count_attempts": attempts, "count_failures": dict(sorted(fails.items())),
               "leaves": {KINDS[k]: v for k, v in counts.items()}, "leaves_total": sum(counts.values()),
               "band_leaves_by": {"astroid": band_by["A"], "cut": band_by["C"]},
               "dec_leaves_by_N": {str(k): v for k, v in sorted(byN.items())},
               "open_boxes": open_boxes, "depth_max": dict(zip(DIRS, depth_max)),
               "volume_fraction": {"band": float(vol["B"]), "decided": float(vol["D"]), "open": float(open_vol),
                                   "open_over_not_band": float(open_vol / claim_vol) if claim_vol else None},
               "volume_exact": {KINDS[k]: frs(v) for k, v in vol.items()},
               "three_images": {"dec_leaves": byN.get(3, 0),
                                "gamma_lower_end_min": None if three_gamma_min is None else frs(three_gamma_min),
                                "threshold_on_paper": frs(gstar),
                                "dec_leaves_with_gamma_lower_end_at_or_below_threshold": three_below_threshold},
               "mismatches": mismatches[:50], "mismatch_count": len(mismatches)}
        criteria = {"1_cover": True, "2_band_leaves": True, "3_no_open": open_boxes == 0,
                    "4_table": len(mismatches) == 0}
        if three_below_threshold:
            inconsistent.append({"what": "a DEC leaf with three images reaches gamma at or below the paper threshold"})
        if inconsistent:
            status = "INCONSISTENT"
        elif stopped:
            status = "PARTIAL"
        elif mismatches:
            status = "MISMATCH"
        elif counts["O"]:
            status = "BUDGET"
        elif counts["X"]:
            status = "UNRESOLVED"
        else:
            status = "COVERED"
        res.update(criteria=criteria, inconsistencies=inconsistent[:50], status=status,
                   cpu_s=time.process_time() - t_cpu, wall_s=time.time() - t_wall)
        return res


def read_dec(path):
    out = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row[6] == "D":
                out[tuple(row[:6])] = row[7]
    return out


def cross_version(plan, path_a, path_b):
    """Every pair of overlapping DEC leaves of two versions must carry the same count."""
    a, b = read_dec(path_a), read_dec(path_b)
    pairs = differ = 0
    examples = []
    for first, second in ((a, b), (b, a)):
        for box, n in first.items():
            anc = box if first is a else plan.parent(box)     # equal boxes are counted once
            while anc is not None:
                m = second.get(anc)
                if m is not None:
                    pairs += 1
                    if m != n:
                        differ += 1
                        if len(examples) < 20:
                            examples.append({"box": list(box), "other": list(anc), "N": [n, m]})
                    break
                anc = plan.parent(anc)
    return {"overlapping_dec_pairs": pairs, "pairs_with_different_N": differ, "examples": examples}


def classical(plan, lit_path):
    """Literature statements next to the formulas used here (PLAN.md; not part of the claim)."""
    with open(lit_path, encoding="utf-8") as f:
        lit = json.load(f)
    return {"literature_sha256": sha256_file(lit_path),
            "used_here": {"astroid": "y1 = -kappa cos^3(chi) / (1+gamma), y2 = kappa sin^3(chi) / (1-gamma), kappa = 2 gamma",
                          "cusps": "y1 = +-2 gamma/(1+gamma), y2 = +-2 gamma/(1-gamma)", "cut": "|y| = 1",
                          "three_image_region": "gamma > 1/3", "table": "4 / 2 / 3 / 1"},
            "statements": lit.get("statements", []), "unconfirmed": lit.get("unconfirmed", [])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(HERE, "PLAN_INPUTS.json"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--library", default=os.path.join(HERE, "build", "liblens_kernel.so"))
    ap.add_argument("--versions", default="")
    ap.add_argument("--budget", type=int, default=None)
    ap.add_argument("--bundle-commit", default="")
    ap.add_argument("--judge-execution", default="")
    ap.add_argument("out")
    args = ap.parse_args()
    # a run started in the background by a non-interactive shell inherits SIGINT as ignored
    signal.signal(signal.SIGINT, signal.default_int_handler)
    plan = Plan(args.inputs, args.case, args.budget)
    if not plan.artificial and not args.judge_execution:
        sys.exit("refused: the lens problem itself, (u, v) = (1, 1), is run once, on the research PC, with "
                 "--judge-execution (PLAN.md).  Artificial inputs run without it.")
    if not plan.artificial and args.budget is not None:
        sys.exit("refused: --budget is only for artificial inputs; the budget of the lens problem is fixed in the plan")
    if os.path.exists(args.out) and os.listdir(args.out):
        sys.exit("output directory must be new or empty")
    os.makedirs(args.out, exist_ok=True)
    kernel = Kernel(args.library)
    if kernel.env != 15:
        sys.exit(f"floating-point environment check failed (lk_env = {kernel.env}, need 15)")
    if not kernel.table_ok:
        sys.exit("the trigonometric table could not be built")
    kernel.set_problem(plan)
    logf = open(os.path.join(args.out, "run.log"), "w", encoding="utf-8")

    def log(msg):
        print(msg, flush=True)
        logf.write(msg + "\n")
        logf.flush()

    build_json = os.path.join(os.path.dirname(os.path.abspath(args.library)), "BUILD.json")
    run = {"started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "inputs": os.path.basename(args.inputs),
           "inputs_sha256": sha256_file(args.inputs), "label": plan.raw.get("label"), "case": plan.case,
           "artificial": plan.artificial, "budget_tests": plan.budget, "budget_overridden": args.budget is not None,
           "kernel_sha256": sha256_file(args.library), "runner_sha256": sha256_file(os.path.abspath(__file__)),
           "lk_env": kernel.env, "bundle_commit": args.bundle_commit, "judge_execution": args.judge_execution,
           "python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
           "logical_cpus": os.cpu_count()}
    if os.path.isfile(build_json):
        with open(build_json, encoding="utf-8") as f:
            build = json.load(f)
        with open(os.path.join(args.out, "BUILD.json"), "w", encoding="utf-8") as f:
            json.dump(build, f, indent=2)
            f.write("\n")
        run["build_library_sha256_matches"] = build.get("library_sha256") == run["kernel_sha256"]
    with open(os.path.join(args.out, "INPUTS.json"), "wb") as f:
        f.write(open(args.inputs, "rb").read())
    versions = [v for v in (args.versions.split(",") if args.versions else plan.versions) if v]
    assert set(versions) <= set(plan.versions)
    results, ledgers = {}, {}
    stopped = False
    for version in versions:
        ledger = os.path.join(args.out, f"LEDGER_{plan.case}_{version}.jsonl.gz")
        ledgers[version] = ledger
        if stopped:   # an interrupt ends the whole run; later versions are recorded as not started
            with ledger_writer(ledger) as f:
                f.write('[0,0,0,0,0,0,"S"]\n')
            results[version] = {"version": version, "status": "PARTIAL", "tests": 0, "leaves": {"OPEN_STOPPED": 1},
                                "leaves_total": 1, "open_boxes": 1, "criteria": {}, "inconsistencies": [],
                                "cpu_s": 0.0, "wall_s": 0.0, "not_started": True}
            continue
        log(f"{plan.case} / {version}: start (budget {plan.budget})")
        results[version] = Engine(plan, kernel, version, log).run(ledger)
        stopped = results[version]["status"] == "PARTIAL"
    result = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "label": plan.raw.get("label"), "case": plan.case,
              "artificial": plan.artificial, "problem": {"u": frs(plan.u), "v": frs(plan.v)},
              "root_box": {d: [frs(plan.lo[j]), frs(plan.hi[j])] for j, d in enumerate(DIRS)}, "eta": frs(plan.eta),
              "inputs_sha256": run["inputs_sha256"], "budget_tests": plan.budget, "versions": results}
    done = [v for v in versions if not results[v].get("not_started")]
    if len(done) >= 2:
        pairs = {}
        for i, va in enumerate(done):
            for vb in done[i + 1:]:
                pairs[f"{va}|{vb}"] = cross_version(plan, ledgers[va], ledgers[vb])
        result["cross_version"] = pairs
        if any(c["pairs_with_different_N"] for c in pairs.values()):
            for v in done:
                results[v]["status"] = "INCONSISTENT"
                results[v]["inconsistencies"] = results[v].get("inconsistencies", []) + [{"what": "two versions disagree"}]
    result["comparison"] = {v: {k: r.get(k) for k in ("status", "tests", "count_attempts", "leaves_total", "open_boxes",
                                                      "depth_max", "cpu_s", "wall_s")}
                            | {"dec_leaves": r["leaves"].get("DEC", 0), "band_leaves": r["leaves"].get("BAND", 0),
                               "open_over_not_band": (r.get("volume_fraction") or {}).get("open_over_not_band")}
                            for v, r in results.items()}
    lit = os.path.join(os.path.dirname(os.path.abspath(args.inputs)), plan.literature) if plan.literature else ""
    if lit and os.path.isfile(lit):
        with open(os.path.join(args.out, "CLASSICAL.json"), "w", encoding="utf-8") as f:
            json.dump(classical(plan, lit), f, indent=2, ensure_ascii=False)
            f.write("\n")
    with open(os.path.join(args.out, "RESULT.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    run["ended"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(os.path.join(args.out, "RUN.json"), "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2)
        f.write("\n")
    for v, r in results.items():
        log(f"{plan.case} / {v}: {r['status']}  tests={r['tests']} leaves={r['leaves_total']} "
            f"open={r['open_boxes']} cpu={r['cpu_s']:.1f}s")
    logf.close()
    names = sorted(n for n in os.listdir(args.out) if n != "RESULT_SHA256SUMS.txt")
    with open(os.path.join(args.out, "RESULT_SHA256SUMS.txt"), "w", encoding="utf-8") as f:
        for n in names:
            f.write(f"{sha256_file(os.path.join(args.out, n))}  {n}\n")


if __name__ == "__main__":
    main()
