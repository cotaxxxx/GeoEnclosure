"""Run the manufactured campaign and exercise both gates on invented ledger rows."""
import argparse
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import entry
import entry_amended
import solver_amended
import synthetic
from common import CFG, HOME, digest, need, save


def toy_row(plan):
    # The coordinates are just the identifiers required by the fixed gate.
    # All values below are invented to meet the schema; no lens function is used.
    point = plan[:3]
    star, circle, count = plan[3:]
    summary = {'star': 'in' if star else 'out', 'circle': 'in' if circle else 'out', 'count': count}
    root_sum = '1/2' if star else '2'
    solver = {**summary, 'detail': {'astroid_polynomial': '1' if star else '-1',
                                   'cut_residual': '-1' if circle else '1'}}
    reader = {**summary, 'detail': {'cube_sum': [root_sum, root_sum],
                                   'cut_margin': '1' if circle else '-1',
                                   'tarski_K': count, 'tarski_K2': count, 'projective_infinity': 0}}
    return {'point': point, 'status': 'COMPLETE', 'wall': 1.0,
            'solver': {'value': solver, 'cpu': 0.01}, 'reader': {'value': reader, 'cpu': 0.01}}


def gate_tests():
    baseline = [toy_row(plan) for plan in CFG['entry']]
    records = {}

    def check(name, rows, expected_old, expected_new, failed_old=(), failed_new=()):
        result = {'original': entry.verdict(rows), 'amended': entry_amended.verdict(rows)}
        for key, status, failed in [('original', expected_old, failed_old),
                                    ('amended', expected_new, failed_new)]:
            need(result[key]['status'] == status, name + ' ' + key)
            need([i for i, passed in enumerate(result[key]['passes']) if not passed] == list(failed),
                 name + ' point verdicts')
        need(result['original']['forecast_cpu'] == result['amended']['forecast_cpu'], name + ' forecast')
        records[name] = result

    check('positive_times', baseline, 'PASS', 'PASS')
    rows = deepcopy(baseline)
    for i in (4, 5, 6):
        rows[i]['solver']['cpu'] = 0.0
    rows[4]['reader']['cpu'] = 0.0
    rows[5]['reader']['cpu'] = 0.0
    check('zero_ticks', rows, 'STOP', 'PASS', (4, 5, 6))
    rows = deepcopy(baseline)
    rows[0]['solver']['cpu'] = CFG['entry_limits']['each_cpu'] + 1
    check('cpu_over_limit', rows, 'STOP', 'STOP', (0,), (0,))
    rows = deepcopy(baseline)
    rows[0]['wall'] = CFG['entry_limits']['wall'] + 1
    check('wall_over_limit', rows, 'STOP', 'STOP', (0,), (0,))
    rows = deepcopy(baseline)
    rows[0]['reader']['value']['count'] += 1
    check('incorrect_count', rows, 'STOP', 'STOP', (0,), (0,))
    rows = deepcopy(baseline)
    rows[0]['reader']['value']['star'] = 'out'
    check('incorrect_boundary', rows, 'STOP', 'STOP', (0,), (0,))
    rows = deepcopy(baseline)
    rows[0]['reader']['value']['detail']['cube_sum'] = ['1/4', '1/2']
    check('excess_enclosure_width', rows, 'STOP', 'STOP', (0,), (0,))
    rows = deepcopy(baseline)
    rows[0]['reader']['cpu'] = 1.0
    check('forecast_over_limit', rows, 'STOP', 'STOP')
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    out = parser.parse_args().out
    out.mkdir(exist_ok=False)
    with patch.object(synthetic, 'campaign', solver_amended.campaign):
        campaign = synthetic.run()
    campaign_path = out / 'campaign.json'
    save(campaign_path, campaign)
    need(campaign_path.read_bytes() == (HOME / 'synthetic_results.json').read_bytes(),
         'amended synthetic campaign differs from original')
    report = {'status': 'PASS', 'campaign_sha256': digest(campaign_path),
              'campaign_byte_identical': True, 'entry_cases': gate_tests()}
    save(out / 'gate_tests.json', report)
    print(f"Synthetic campaign identical; {len(report['entry_cases'])} gate cases passed.")


if __name__ == '__main__':
    main()
