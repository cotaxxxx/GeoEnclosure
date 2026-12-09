"""Producer: universal rational direction-cover ledger and an additional point ledger."""
import argparse, json, re, sys, time
from pathlib import Path
from fractions import Fraction as F
from common import CFG, GRADE, HOME, Budget, Unresolved, Count, digest, need, points, read, save, verify_manifest

def campaign(model, strata, grid, limit, depth_limit, emit):
    counter = Count(limit)
    active = 'algebra'
    leaves = 0
    witnesses = 0
    try:
        counter.take(active)
        algebra = model.derive()
        need(algebra['identities'] and set(algebra['masks']) == {'star', 'circle'}, 'algebra record')
        emit({'role': 'algebra', **algebra})
        for idx, stratum in enumerate(strata):
            todo = [('', F(0), F(1))]
            while todo:
                path, l, r = todo.pop()
                active = f'stratum {idx}, path {path}'
                counter.take(active)
                lo, hi = model.bound(l, r)
                need(lo <= hi, 'reversed interval')
                row = {'role': 'box', 'stratum': stratum, 'id': idx, 'path': path, 'p': [str(l), str(r)], 'weight': [str(lo), str(hi)]}
                if lo > 0:
                    row.update(action='LEAF', claim=model.label(stratum, algebra['masks']))
                    emit(row)
                    leaves += 1
                else:
                    if len(path) >= depth_limit:
                        emit({**row, 'action': 'UNRESOLVED'})
                        raise Unresolved('producer depth cap')
                    emit({**row, 'action': 'SPLIT'})
                    m = (l + r) / 2
                    todo.extend([(path + '1', m, r), (path + '0', l, m)])
        for triple in grid:
            active = 'point ' + ','.join(triple)
            counter.take(active)
            out = model.point(*triple)
            if 'on' not in (out['star'], out['circle']):
                stratum = next((s for s in strata if F(s[0]) < F(triple[0]) < F(s[1]) or F(s[0]) == F(s[1]) == F(triple[0])))
                table = model.label(stratum, algebra['masks'])['counts']
                need(out['count'] == table[out['star'] + '/' + out['circle']], 'point roots versus universal count')
            else:
                need(out['count'] is None, 'boundary mask')
            emit({'role': 'point', 'coordinates': list(triple), **out})
            witnesses += 1
        status = 'COVERED'
        why = None
    except (Budget, Unresolved, ValueError, ArithmeticError) as e:
        status = 'BUDGET' if isinstance(e, Budget) else 'UNRESOLVED' if isinstance(e, Unresolved) else 'INVALID'
        why = str(e)
    return dict(status=status, reason=why, position=active, calls=counter.used, limit=limit, leaves=leaves, points=witnesses, grade=GRADE)

def main():
    import radius_proof
    from entry_amended import verify
    ap = argparse.ArgumentParser()
    ap.add_argument('out', type=Path)
    ap.add_argument('--execution-approval', required=True)
    args = ap.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.execution_approval) or args.execution_approval in (CFG['ruling'], CFG['base'], read(HOME / 'entry_results/identity.json')['freeze']):
        ap.error('separate Judge execution approval commit required')
    verify_manifest('SHA256SUMS.txt')
    need(verify(HOME / 'entry_results')['status'] == 'PASS', 'entry failed')
    args.out.mkdir(exist_ok=False)
    save(args.out / 'identity.json', dict(approval=args.execution_approval, manifest=digest(HOME / 'SHA256SUMS.txt'), inputs=digest(HOME / 'PLAN_INPUTS.json'), grade=GRADE))
    ledger = args.out / 'ledger.jsonl'
    start = time.process_time()
    with ledger.open('x', buffering=1) as f:

        def emit(row):
            f.write(json.dumps(row, sort_keys=True) + '\n')
        try:
            result = campaign(radius_proof, CFG['strata'], points(), CFG['calls']['solver'], CFG['depth']['solver'], emit)
        except KeyboardInterrupt:
            result = {'status': 'INTERRUPTED', 'grade': GRADE, 'reason': 'SIGINT; see partial ledger'}
    result.update(cpu=time.process_time() - start, ledger_sha256=digest(ledger))
    save(args.out / 'result.json', result)
    print(json.dumps(result))
    return 0 if result['status'] == 'COVERED' else 2
if __name__ == '__main__':
    sys.exit(main())
