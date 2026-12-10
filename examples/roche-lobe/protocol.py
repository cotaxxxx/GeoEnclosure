"""Fixed inputs, wire format, common acceptance criteria and budget accounting."""
import hashlib
import json
import subprocess
import time
from fractions import Fraction as Q
from pathlib import Path

HOME = Path(__file__).resolve().parent
CFG = json.loads((HOME / "PLAN_INPUTS.json").read_text())
LIMITS = tuple(map(Q, CFG["lower"]))
HALF = Q(1, 2)
STRATA = (("open", Q(0), HALF), ("atom", HALF, HALF))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(path):
    return json.loads(Path(path).read_text())


def save(path, obj):
    with Path(path).open("x") as out:
        json.dump(obj, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_manifest(name):
    subprocess.run(["sha256sum", "--quiet", "-c", name], cwd=HOME, check=True)


def pack(pair):
    return list(map(str, pair))


def unpack(pair):
    require(len(pair) == 2, "interval arity")
    lo, hi = map(Q, pair)
    require(lo <= hi, "interval endpoints reversed")
    return lo, hi


def label(stratum):
    return {"order": [">", "=" if stratum == "atom" else ">", ">", "="],
            "normalized_lower": CFG["lower"]}


def inspect_point(m, record):
    intervals = list(map(unpack, record["C"]))
    require(len(intervals) == 5, "five critical values required")
    width = Q(CFG["entry_limits"]["width"])
    require(all(hi - lo <= width for lo, hi in intervals), "C width")
    exact = 3 - m * (1 - m)
    require(intervals[3:] == [(exact, exact)] * 2, "triangle value")
    for i, scale in enumerate((m, m * (1 - 2*m), m)):
        if i == 1 and m == HALF:
            require(overlap(intervals[1], intervals[2]), "equal-mass reflection")
        else:
            require(intervals[i][0] - intervals[i+1][1] > LIMITS[i]*scale, "critical-value gap")
    return intervals


def overlap(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def compare_points(m, producer, independent):
    left = inspect_point(m, producer)
    right = inspect_point(m, independent)
    require(all(overlap(a, b) for a, b in zip(left, right)), "disjoint C enclosures")


class Stop(Exception):
    def __init__(self, status):
        self.status = status
        super().__init__(status)


class Budget:
    def __init__(self, cap):
        self.cap = cap
        self.used = 0
        self.position = ""

    def visit(self, position):
        self.position = position
        if self.used >= self.cap:
            raise Stop("BUDGET")
        self.used += 1


def publish_run(directory, execute, identity):
    directory.mkdir(exist_ok=False)
    save(directory / "identity.json", identity)
    start = time.process_time_ns()
    ledger = directory / "ledger.jsonl"
    with ledger.open("x", buffering=1) as out:
        def emit(row):
            out.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
        try:
            result = execute(emit)
        except KeyboardInterrupt:
            result = {"status": "INTERRUPTED", "reason": "SIGINT; inspect partial ledger"}
        except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as exc:
            result = {"status": "UNCONFIRMED", "reason": str(exc)}
    result.update(grade=CFG["grade"], cpu_ns=time.process_time_ns()-start, ledger_sha256=digest(ledger))
    save(directory / "result.json", result)
    print(json.dumps(result, sort_keys=True))
    return result
