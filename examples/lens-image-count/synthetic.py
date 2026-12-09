"""Manufactured polynomial, toy boundaries and adversarial ledgers; no lens evaluations."""
import argparse, copy, json
from fractions import Fraction as F
from pathlib import Path
import sympy as sp
from angles import times, positive_angle_roots
from common import CFG, save
from solver import campaign
from reader import audit
STRATA = [['-2', '-1', 'open'], ['-1', '-1', 'point'], ['-1', '0', 'open']]
GRID = [('-1', u, v) for u, v in (('1/4', '1/2'), ('1/4', '-1/2'), ('-1/4', '1/2'), ('-1/4', '-1/2'), ('0', '1/2'), ('1/4', '0'), ('0', '0'), ('1/2', '1/4'))]

def side(x):
    return 'in' if x > 0 else 'out' if x < 0 else 'on'

class ToySolver:

    @staticmethod
    def derive():
        return {'identities': {'factor': '(z-6)(z-v)((z-3)^2-u)'}, 'masks': {'star': 'u=0', 'circle': 'v=0'}}

    @staticmethod
    def bound(l, r):
        return (F(1), F(1))

    @staticmethod
    def label(st, m):
        return dict(boundaries=m, counts={'in/in': 4, 'in/out': 3, 'out/in': 2, 'out/out': 1}, phase=st[2])

    @staticmethod
    def point(g, u, v):
        u, v = map(F, (u, v))
        z = sp.Symbol('z')
        pol = sp.Poly((z - 6) * (z - v) * ((z - 3) ** 2 - u), z, domain='QQ')
        n = int(pol.count_roots(0, sp.oo)) if u and v else None
        return dict(star=side(u), circle=side(v), count=n, detail={'coeff': list(map(str, pol.all_coeffs()))})

class ToyReader:

    @staticmethod
    def derive():
        return {'identities': {'roots': '6, v, and 3 plus/minus sqrt(u)'}, 'masks': {'circle': 'v=0', 'star': 'u=0'}}

    @staticmethod
    def bound(l, r):
        return (1 + l - r, 1 + r - l)

    @staticmethod
    def label(st, m):
        return dict(boundaries=m, counts={a + '/' + b: 1 + 2 * (a == 'in') + (b == 'in') for a in ('in', 'out') for b in ('in', 'out')}, phase=st[2])

    @staticmethod
    def point(g, u, v):
        u, v = map(F, (u, v))
        p = times(times([-6, 1], [-v, 1]), [9 - u, -6, 1])
        n = positive_angle_roots(p, [0, 1])[0] if u and v else None
        return dict(star=side(u), circle=side(v), count=n, detail={'poly': list(map(str, p))})

class Incomplete(ToyReader):

    @staticmethod
    def bound(l, r):
        if r <= F(1, 2):
            return (F(1), F(1))
        return (F(0), F(2))

def run():
    result = {'model': 'manufactured positive-half-line polynomial', 'runs': {}, 'corruptions': {}}
    good = None
    for cap in CFG['synthetic_caps']:
        log = []
        out = campaign(ToySolver, STRATA, GRID, cap, 6, log.append)
        result['runs'][f'solver_{cap}'] = {'result': out, 'ledger': log}
        if out['status'] == 'COVERED':
            good = (out, log)
    assert good is not None and result['runs']['solver_2']['result']['status'] == 'BUDGET'

    def check(cap, rows, model=ToyReader, depth=8):
        trace = []
        summary = audit(model, STRATA, GRID, rows, good[0], cap, depth, trace.append)
        return dict(result=summary, ledger=trace)
    for cap in CFG['synthetic_caps']:
        rec = check(cap, good[1])
        result['runs'][f'reader_{cap}'] = rec
    passed = result['runs']['reader_32']['result']
    assert result['runs']['reader_2']['result']['status'] == 'BUDGET'
    assert passed['status'] == 'VERIFIED' and passed['extra_splits'] == 3 and (passed['max_extra_depth'] == 1)
    for typ in ['off_by_one', 'boundary_swap', 'missing_leaf', 'wrong_threshold', 'missing_point', 'disjoint_weight', 'wrong_point']:
        rows = copy.deepcopy(good[1])
        leaf = rows[1]
        if typ == 'off_by_one':
            leaf['claim']['counts']['in/in'] += 1
        elif typ == 'boundary_swap':
            leaf['claim']['boundaries'] = {'star': 'v=0', 'circle': 'u=0'}
        elif typ == 'missing_leaf':
            del rows[2]
        elif typ == 'wrong_threshold':
            leaf['claim']['phase'] = 'invented'
        elif typ == 'missing_point':
            rows.pop()
        elif typ == 'disjoint_weight':
            leaf['weight'] = ['12', '13']
        else:
            rows[-1]['count'] += 1
        bad = check(32, rows)
        assert bad['result']['status'] == 'UNCONFIRMED', typ
        result['corruptions'][typ] = bad
    bad = check(32, good[1], Incomplete, 2)
    assert bad['result']['status'] == 'UNRESOLVED' and any((r.get('action') == 'PROVED' for r in bad['ledger']))
    assert bad['result']['leaves'] == 0
    result['corruptions']['one_child_only'] = bad
    # Independent arithmetic primitives: multiple roots, zero root, sign filter at a root.
    p = times(times([-1, 1], [-1, 1]), times([2, 1], [0, 1]))
    assert positive_angle_roots(p, [0, 1])[0] == 1
    assert positive_angle_roots(p, [0, 0, 1])[0] == 2
    result['status'] = 'PASS'
    return result
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    doc = run()
    if a.out:
        save(a.out, doc)
    print(json.dumps({k: (s['result']['status'], s['result']['calls']) for k, s in doc['runs'].items()}))
