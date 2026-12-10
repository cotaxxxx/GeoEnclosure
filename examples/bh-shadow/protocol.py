"""Fixed inputs, wire records and common resource accounting."""
import hashlib
import json
import subprocess
import time
from fractions import Fraction
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "PLAN_INPUTS.json").read_text())
EXPECTED_TABLE = {"inside": 0, "outside": 2, "horizon": 1, "rim": None}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return Path(path).read_text()


def load(path):
    return json.loads(read(path))


def save(path, value):
    with Path(path).open("x") as out:
        json.dump(value, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest(name):
    subprocess.run(["sha256sum","--quiet","-c",name], cwd=ROOT, check=True)


def samples():
    return list(product(*CFG["grid"]))


def pack(bounds):
    return [str(x) for x in bounds]


def unpack(bounds):
    require(len(bounds)==2, "two bounds required")
    left, right = map(Fraction, bounds)
    require(left <= right, "unordered bounds")
    return left, right


def classification(row):
    return row["side"], row["count"]


class Stop(Exception):
    pass


class Counter:
    def __init__(self, cap):
        self.cap = cap
        self.used = 0
        self.where = ""

    def visit(self, place):
        self.where = place
        if self.used == self.cap:
            raise Stop("BUDGET")
        self.used += 1


def publish(out, identity, execute):
    out.mkdir(exist_ok=False)
    save(out/"identity.json", identity)
    ledger = out/"ledger.jsonl"
    start = time.process_time_ns()
    with ledger.open("x", buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+"\n")
        try:
            result = execute(emit)
        except KeyboardInterrupt:
            result = {"status":"INTERRUPTED","reason":"SIGINT; partial ledger retained"}
        except (ValueError, OSError, ArithmeticError, TypeError, KeyError) as exc:
            result = {"status":"UNCONFIRMED","reason":str(exc)}
    result.update(cpu_ns=time.process_time_ns()-start, ledger_sha256=digest(ledger), grade=CFG["grade"])
    save(out/"result.json", result)
    print(json.dumps(result, sort_keys=True))
    return result
