"""Rebuild quadrant certificates, direction cover and point counts independently."""
import argparse, json, sys, time
from pathlib import Path
from fractions import Fraction as F
from common import CFG, GRADE, HOME, Budget, Unresolved, Count, digest, need, points, read, save, signature, verify_manifest

def audit(model, strata, grid, rows, source, limit, depth_limit, emit):
    budget = Count(limit)
    splits = leaves = point_count = 0
    maxdepth = 0
    where = 'source'
    try:
        need(source['status'] == 'COVERED', 'incomplete producer ledger')
        data = iter(rows)
        consumed = 0

        def take(role):
            nonlocal consumed
            row = next(data, None)
            need(row is not None and row['role'] == role, f'missing or unexpected {role} row')
            consumed += 1
            return row
        where = 'algebra'
        budget.take(where)
        own = model.derive()
        original = take('algebra')
        need(bool(own['identities']) and own['masks'] == original['masks'], 'boundary identities')
        emit({'role': 'independent_algebra', **own})
        for idx, stratum in enumerate(strata):
            original_boxes = [('', F(0), F(1))]
            claim = model.label(stratum, own['masks'])
            while original_boxes:
                opath, left, right = original_boxes.pop()
                where = f'source stratum {idx}, path {opath}'
                row = take('box')
                need((row['id'], row['path'], row['stratum'], row['p']) == (idx, opath, stratum, [str(left), str(right)]), 'missing or displaced source coverage')
                if row['action'] == 'SPLIT':
                    budget.take(where)
                    need(len(opath) < CFG['depth']['solver'], 'invalid producer split')
                    mid = (left + right) / 2
                    original_boxes.extend([(opath + '1', mid, right), (opath + '0', left, mid)])
                    continue
                need(row['action'] == 'LEAF' and row['claim'] == claim, 'incorrect leaf count, boundary or shear tag')
                need(F(row['weight'][1]) >= F(row['weight'][0]) > 0, 'invalid producer weight')
                todo = [('', left, right)]
                while todo:
                    path, l, r = todo.pop()
                    where = f'stratum {idx}, producer {opath}, reader {path}'
                    budget.take(where)
                    maxdepth = max(maxdepth, len(path))
                    low, high = model.bound(l, r)
                    need(low <= high, 'reversed independent enclosure')
                    if not path:
                        need(low <= F(row['weight'][1]) and F(row['weight'][0]) <= high, 'disjoint direction weights')
                    meta = dict(role='reader_box', id=idx, source_path=opath, path=path, p=[str(l), str(r)], own_weight=[str(low), str(high)])
                    if high <= 0:
                        emit({**meta, 'action': 'UNCONFIRMED'})
                        raise ValueError('nonpositive direction weight')
                    if low > 0:
                        emit({**meta, 'action': 'PROVED'})
                        continue
                    if len(path) >= depth_limit:
                        emit({**meta, 'action': 'UNRESOLVED'})
                        raise Unresolved('reader depth cap')
                    emit({**meta, 'action': 'SPLIT'})
                    splits += 1
                    mid = (l + r) / 2
                    todo.extend([(path + '1', mid, r), (path + '0', l, mid)])
                leaves += 1
                emit(dict(role='leaf_verified', id=idx, source_path=opath, claim=claim))
        for triple in grid:
            where = 'point ' + ','.join(triple)
            row = take('point')
            need(row['coordinates'] == list(triple), 'point order')
            budget.take(where)
            check = model.point(*triple)
            need(signature(row) == signature(check), 'point count or boundary classification')
            if 'on' not in (check['star'], check['circle']):
                stratum = next((s for s in strata if F(s[0]) < F(triple[0]) < F(s[1]) or F(s[0]) == F(s[1]) == F(triple[0])))
                need(check['count'] == model.label(stratum, own['masks'])['counts'][check['star'] + '/' + check['circle']], 'independent point count versus branch theorem')
            else:
                need(check['count'] is None, 'excluded point')
            emit(dict(role='reader_point', coordinates=list(triple), **check))
            point_count += 1
        need(next(data, None) is None and consumed == source['calls'] and (consumed <= source['limit'] <= CFG['calls']['solver']), 'extra rows or producer budget mismatch')
        need(leaves == source['leaves'] and point_count == source['points'], 'producer totals')
        status = 'VERIFIED'
        why = None
    except (Budget, Unresolved, ValueError, KeyError, TypeError, IndexError, ArithmeticError) as e:
        status = 'BUDGET' if isinstance(e, Budget) else 'UNRESOLVED' if isinstance(e, Unresolved) else 'UNCONFIRMED'
        why = str(e)
    return dict(status=status, reason=why, position=where, calls=budget.used, limit=limit, leaves=leaves, points=point_count, extra_splits=splits, max_extra_depth=maxdepth, grade=GRADE)

def main():
    import angle_proof
    ap = argparse.ArgumentParser()
    ap.add_argument('run', type=Path)
    ap.add_argument('out', type=Path)
    args = ap.parse_args()
    if args.out.resolve().is_relative_to(args.run.resolve()):
        ap.error('reader output must be outside solver output')
    verify_manifest('SHA256SUMS.txt')
    args.out.mkdir(exist_ok=False)
    start = time.process_time()
    ledger = args.run / 'ledger.jsonl'
    out = args.out / 'ledger.jsonl'
    with out.open('x', buffering=1) as log:

        def emit(row):
            log.write(json.dumps(row, sort_keys=True) + '\n')
        try:
            src = read(args.run / 'result.json')
            ident = read(args.run / 'identity.json')
            need(ident['manifest'] == digest(HOME / 'SHA256SUMS.txt') and ident['inputs'] == digest(HOME / 'PLAN_INPUTS.json'), 'source identity')
            need(src['ledger_sha256'] == digest(ledger), 'source ledger digest')
            with ledger.open() as f:
                res = audit(angle_proof, CFG['strata'], points(), map(json.loads, f), src, CFG['calls']['reader'], CFG['depth']['reader'], emit)
        except KeyboardInterrupt:
            res = {'status': 'INTERRUPTED', 'reason': 'SIGINT; see partial reader ledger', 'grade': GRADE}
        except (OSError, ValueError, KeyError, TypeError) as e:
            res = {'status': 'UNCONFIRMED', 'reason': str(e), 'grade': GRADE}
    res.update(cpu=time.process_time() - start, ledger_sha256=digest(out))
    save(args.out / 'result.json', res)
    print(json.dumps(res))
    return 0 if res['status'] == 'VERIFIED' else 2
if __name__ == '__main__':
    sys.exit(main())
