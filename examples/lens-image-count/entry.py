"""One physical entry suite with exclusive output. verify uses stored intervals only."""
import argparse, json, os, platform, re, resource, subprocess, sys, time
from pathlib import Path
from fractions import Fraction as F
from common import CFG, GRADE, HOME, digest, need, read, save, signature, verify_manifest
LIMIT = CFG['entry_limits']

def worker(index):
    import radial, angles
    point = CFG['entry'][index][:3]
    out = {}
    for name, fn in (('solver', radial.point), ('reader', angles.point)):
        tic = time.process_time()
        data = fn(*point)
        secs = time.process_time() - tic
        out[name] = {'value': data, 'cpu': secs}
    print(json.dumps(out, allow_nan=False))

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
                ok &= 0 < t <= LIMIT['each_cpu'] and signature(rec['value']) == expected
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

def verify(out):
    verify_manifest('FROZEN.sha256')
    need(read(out / 'identity.json')['frozen_manifest'] == digest(HOME / 'FROZEN.sha256'), 'entry source identity')
    summary = verdict([read(out / f'point_{i}.json') for i in range(len(CFG['entry']))])
    need(summary == read(out / 'summary.json'), 'entry summary mismatch')
    return summary

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('action', choices=['worker', 'measure', 'verify'])
    ap.add_argument('arg')
    ap.add_argument('--freeze')
    args = ap.parse_args()
    if args.action == 'worker':
        worker(int(args.arg))
        return
    out = Path(args.arg)
    if args.action == 'verify':
        print(json.dumps(verify(out)))
        return
    need(re.fullmatch('[a-f0-9]{40}', args.freeze or ''), 'entry freeze commit')
    verify_manifest('FROZEN.sha256')
    out.mkdir(exist_ok=False)
    import sympy
    save(out / 'identity.json', dict(freeze=args.freeze, frozen_manifest=digest(HOME / 'FROZEN.sha256'), utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), python=sys.version, sympy=sympy.__version__, platform=platform.platform(), cpu=next((s.partition(':')[2].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')), 'unknown'), grade=GRADE))
    rows = []
    for i, p in enumerate(CFG['entry']):
        start = time.monotonic()

        def cap():
            resource.setrlimit(resource.RLIMIT_CPU, (LIMIT['pair_cpu'], LIMIT['pair_cpu']))
        try:
            pr = subprocess.run(['env', '--default-signal=INT', sys.executable, '-B', str(Path(__file__).resolve()), 'worker', str(i)], capture_output=True, text=True, preexec_fn=cap, timeout=LIMIT['wall'])
            state = 'COMPLETE' if pr.returncode == 0 else 'FAILED'
            payload = json.loads(pr.stdout) if pr.returncode == 0 else {'error': pr.stderr[-1600:], 'exit': pr.returncode}
        except subprocess.TimeoutExpired:
            state, payload = ('TIMEOUT', {})
        row = {'point': p[:3], 'status': state, 'wall': time.monotonic() - start, **payload}
        save(out / f'point_{i}.json', row)
        rows.append(row)
    summary = verdict(rows)
    save(out / 'summary.json', summary)
    print(json.dumps(summary))
    return 0 if summary['status'] == 'PASS' else 2
if __name__ == '__main__':
    sys.exit(main())
