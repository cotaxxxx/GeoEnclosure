"""File formats, resource accounting and hashing; no physical classification."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import subprocess
HOME = Path(__file__).resolve().parent
CFG = json.loads((HOME / 'PLAN_INPUTS.json').read_text())
GRADE = CFG['grade']

class Budget(Exception):
    pass

class Unresolved(Exception):
    pass

class Count:

    def __init__(self, limit):
        self.limit = limit
        self.used = 0

    def take(self, where):
        if self.used >= self.limit:
            raise Budget(where)
        self.used += 1

def need(ok, why):
    if not ok:
        raise ValueError(why)

def save(path, value):
    with path.open('x') as f:
        json.dump(value, f, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')

def read(path):
    return json.loads(path.read_text())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify_manifest(name):
    subprocess.run(['sha256sum', '--quiet', '-c', name], cwd=HOME, check=True)

def points():
    from itertools import product
    return product(*(CFG['grid'][k] for k in ('g', 'u', 'v')))

def coeffs(poly, variables):
    from sympy import Poly
    return [[list(exps), str(q)] for exps, q in Poly(poly, *variables, domain='QQ').terms()]

def signature(row):
    return {k: row[k] for k in ('star', 'circle', 'count')}
