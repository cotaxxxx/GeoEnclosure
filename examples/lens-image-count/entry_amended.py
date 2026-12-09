"""Judge-approved read-only re-evaluation of the original seven entry records."""
import json
from fractions import Fraction as F

import entry
from common import CFG, GRADE, HOME, digest, need, read, signature, verify_manifest

LIMIT = CFG['entry_limits']

def verdict(rows):
    passed = []
    times = {'solver': [], 'reader': []}
    need(len(rows) == len(CFG['entry']), 'entry list length')
    for n, (row, plan) in enumerate(zip(rows, CFG['entry'])):
        ok = row['point'] == plan[:3] and row['status'] == 'COMPLETE' and (row['wall'] <= LIMIT['wall'])
        if ok:
            expected = {'star': 'in' if plan[3] else 'out', 'circle': 'in' if plan[4] else 'out', 'count': plan[5]}
            for role in times:
                rec = row[role]
                t = rec['cpu']
                times[role].append(t)
                ok &= t <= LIMIT['each_cpu'] and signature(rec['value']) == expected
            r = row['reader']['value']['detail']
            l, h = map(F, r['cube_sum'])
            ok &= 0 <= h - l <= F(CFG['cube_width']) and (h < 1 if plan[3] else l > 1)
            ok &= r['tarski_K'] + r['tarski_K2'] == 2 * (plan[5] - r['projective_infinity'])
            ok &= (F(r['cut_margin']) > 0) == plan[4]
            s = row['solver']['value']['detail']
            ok &= (F(s['astroid_polynomial']) > 0) == plan[3] and (F(s['cut_residual']) < 0) == plan[4]
            ok &= row['solver']['cpu'] + row['reader']['cpu'] <= LIMIT['pair_cpu']
        passed.append(bool(ok))
    complete = all((len(t) == len(rows) for t in times.values()))
    maxima = {k: max(t, default=None) for k, t in times.items()}
    estimate = LIMIT['forecast_overhead'] + LIMIT['forecast_factor'] * sum((CFG['calls'][k] * maxima[k] for k in times)) if complete else None
    return {'status': 'PASS' if all(passed) and estimate is not None and (estimate <= LIMIT['forecast_cpu']) else 'STOP', 'passes': passed, 'cpu_max': maxima, 'forecast_cpu': estimate, 'grade': GRADE}

def assessment(out):
    need(out.resolve() == (HOME / 'entry_results').resolve(), 'registered entry directory required')
    verify_manifest('AMENDMENT.sha256')
    original = entry.verify(out)
    rows = [read(out / f'point_{i}.json') for i in range(len(CFG['entry']))]
    return {
        'approval': 'LENS_CHECK_ENTRY_AMENDMENT_APPROVAL',
        'ruling_commit': '8fd45a68acf4ac1e7bad3ad7c6520d7c7f8941c8',
        'original_bundle_commit': '53805549679cb5b8bb073cc45e458b870c100e4e',
        'amendment_manifest_sha256': digest(HOME / 'AMENDMENT.sha256'),
        'original': original,
        'amended': verdict(rows),
    }


def verify(out):
    record = assessment(out)
    need(record == read(HOME / 'entry_amendment' / 'assessment.json'), 'amendment record mismatch')
    return record['amended']


if __name__ == '__main__':
    result = verify(HOME / 'entry_results')
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    raise SystemExit(0 if result['status'] == 'PASS' else 2)
