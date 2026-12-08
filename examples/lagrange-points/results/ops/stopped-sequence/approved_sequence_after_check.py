#!/usr/bin/env python3
"""One approved overnight sequence; operational metadata only, no retries.

Wait for the already running independent Lagrange operator, register its saved
outputs, then run and register E4 RUN2 once. No signals, timeouts, scientific
settings, mathematical acceptance rules, or automatic restarts are introduced.
All supervisor stdout logs live outside either scientific working root.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import subprocess
import time

QROOT = Path('/home/daybreak/APPROVED_SEQUENCE_20261208')
CROOT = Path('/home/daybreak/LAGRANGE_CHECK_20261208_73875f0')
EROOT = Path('/home/daybreak/SHAPE_ST_E4_RUN2_20261208_aaa1011')
ORDER = '1c0a3928f80f7961f31a4da6e634a9c792f9979c'
E4_APPROVAL = 'aaa101106737ebf2e178c26aa8ae8f0a1ad4df72'
CHECK_APPROVAL = '73875f005b8692936571c454658dee456b4ae332'
CHECK_BASE = '3f173e8b8328a6a462a95049be9eff15dd2e1a7b'
ORDER_DECISION = 'complete_third_register_then_e4_run2'
USER_CHOICE = '③を完了・登録してから、新しい E4 を一回実行する（推奨）'
CHECK_BRANCH = 'dig/lagrange-points-check-result-20261208'
E4_BRANCH = 'evidence/triaxial-chat'
CHECK_REPO = 'https://github.com/cotaxxxx/GeoEnclosure.git'
E4_REPO = 'https://github.com/cotaxxxx/bg-triaxial-family.git'
SCRIPTS = {
    'CHECK_PACKAGE': (CROOT / 'package_result.py', '8363701ea0ba10d9927a3454bb2c890df77b4907362b380c4db6b1371e08058f'),
    'CHECK_REGISTER': (CROOT / 'lagrange_independent_register_once.py', '873209f86c443277a1b5205b47de113d46a0444f13c3383e3a401458d759330c'),
    'E4_OPERATOR': (EROOT / 'operator_once.py', 'd30b6405a51d8ed5560c546bbeae09c0c70ea3371d51e01cb6a76bcf9de0cbb7'),
    'E4_PACKAGE': (EROOT / 'package_result.py', '155fdf1b32f6bd93f03466346e0f9a6f7dcd325c8ae53899c9a2b4418694da74'),
    'E4_REGISTER': (EROOT / 'e4_register_once.py', '140658c26af6b45452fa206b3e851b956e69cb8503fea6173672d5e0b44e7f8b'),
}
RESEARCH_NAMES = {
    'run_comparison.py', 'run_case.py', 'verify_certificate.py',
    'build_bundle.py', 'synthetic_checks.py', 'run_e4.py', 'bench_e4.py',
    'bench_v60.py', 'lagrange_independent_classical_record.py',
    'run_intervals.py', 'curvature_consistency.py', 'kernel',
}
state = {}
ENV = os.environ.copy()
ENV['GIT_TERMINAL_PROMPT'] = '0'


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def new_json(path, value):
    with path.open('xb') as stream:
        stream.write(encoded(value))
        stream.flush()
        os.fsync(stream.fileno())


def json_object(path):
    value = json.loads(path.read_text(encoding='utf-8'))
    if type(value) is not dict:
        raise ValueError('metadata must be a JSON object: ' + str(path))
    return value


def update(status, stage, **detail):
    state.update(status=status, stage=stage, updated_utc=utc(), **detail)
    temporary = QROOT / 'SEQUENCE_STATUS.json.tmp'
    with temporary.open('wb') as stream:
        stream.write(encoded(state))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, QROOT / 'SEQUENCE_STATUS.json')
    event = {'utc': state['updated_utc'], 'status': status, 'stage': stage, **detail}
    with (QROOT / 'SEQUENCE_EVENTS.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + '\n')
        stream.flush()
    print(json.dumps(event, ensure_ascii=False, sort_keys=True), flush=True)


class Stop(Exception):
    pass


def proc(pid):
    try:
        fields = Path('/proc', str(pid), 'stat').read_text().rsplit(')', 1)[1].split()
        return {'pid': pid, 'state': fields[0], 'ppid': int(fields[1]),
                'pgid': int(fields[2]), 'start_ticks': int(fields[19])}
    except FileNotFoundError:
        return None


def alive(pid, start_ticks=None):
    row = proc(pid)
    return row is not None and row['state'] not in ('Z', 'X') and (
        start_ticks is None or row['start_ticks'] == start_ticks)


def scoped_processes(roots, groups=(), global_names=False):
    """Inspect process identities and executable names, never output values."""
    excluded = set()
    cursor = os.getpid()
    while cursor and cursor not in excluded:
        excluded.add(cursor)
        parent = proc(cursor)
        cursor = 0 if parent is None else parent['ppid']
    found = []
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit() or int(entry.name) in excluded:
            continue
        try:
            row = proc(int(entry.name))
            if row is None or row['state'] in ('Z', 'X'):
                continue
            args = [item.decode('utf-8', 'replace') for item in
                    (entry / 'cmdline').read_bytes().split(b'\0') if item]
            names = {Path(arg).name for arg in args}
            paths = [Path(os.readlink(entry / name)) for name in ('cwd', 'exe')]
            paths.extend(Path(arg) for arg in args if arg.startswith('/'))
            scoped = any(path == root or root in path.parents for root in roots for path in paths)
            matched = sorted(names & RESEARCH_NAMES)
            if scoped or row['pgid'] in groups or global_names and matched:
                found.append({**row, 'scripts': matched, 'scoped': scoped,
                              'recorded_group': row['pgid'] in groups})
        except (FileNotFoundError, ProcessLookupError):
            continue
        except PermissionError:
            # Unreadable processes owned by another user cannot be one of the
            # daybreak calculation descendants; same-user failures are fatal.
            try:
                if entry.stat().st_uid == os.geteuid():
                    raise
            except FileNotFoundError:
                continue
    return found


def last_event(path):
    last = None
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            if line.strip():
                last = json.loads(line)
    return last


def await_final_operator(root, label, expected_pid=None, expected_start=None):
    latch = json_object(root / 'RUN_STARTED.json')
    pid = latch.get('pid')
    if type(pid) is not int or pid <= 0 or expected_pid is not None and pid != expected_pid:
        raise Stop(label + ': operator PID metadata is invalid')
    ticks = latch.get('process_start_ticks', expected_start)
    while True:
        if alive(pid, ticks):
            update('WAITING', label + '_FINISH', waiting_operator_pid=pid)
            time.sleep(30)
            continue
        try:
            result = json_object(root / 'OPERATOR_RESULT.json')
            event = last_event(root / 'OPERATOR_EVENTS.jsonl')
        except (OSError, ValueError) as exc:
            raise Stop(label + ': operator ended without readable final records: ' + str(exc))
        if (type(event) is not dict
                or event.get('event', event.get('stage')) != 'OPERATOR_FINISHED'
                or event.get('status') != result.get('status')
                or not isinstance(result.get('status'), str)):
            raise Stop(label + ': operator ended without matching OPERATOR_FINISHED')
        groups = {step['pgid'] for step in result.get('steps', [])
                  if type(step.get('pgid')) is int and step['pgid'] > 0}
        active = scoped_processes([root], groups)
        owned = [row for row in result.get('remaining_owned_processes', [])
                 if alive(row['pid'], row.get('start_ticks'))]
        if active or owned:
            update('WAITING', label + '_CALCULATIONS_STOPPED',
                   remaining_processes=active, remaining_owned_processes=owned)
            time.sleep(30)
            continue
        status = result['status']
        state['operator_statuses'][label] = status
        if status == 'PARTIAL':
            state['known_failures'].append({'stage': label, 'status': status,
                                             'reason': result.get('reason')})
        update('RUNNING', label + '_FINALIZED', waiting_operator_pid=None,
               remaining_processes=[], remaining_owned_processes=[],
               operator_status=status)
        return {'status': status, 'reason': result.get('reason'),
                'operator_record_sha256': sha(root / 'OPERATOR_RESULT.json'),
                'final_event': event, 'pid': pid, 'process_start_ticks': ticks}


def execute(label, argv):
    """One invocation, no retry/timeout; child is not killed on supervisor exit."""
    record = {'stage': label, 'argv': argv, 'started_utc': utc(), 'pid': None,
              'returncode': None, 'log': str(QROOT / (label + '.log'))}
    state['steps'].append(record)
    update('RUNNING', label, active_step=record)
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with Path(record['log']).open('xb') as log:
        child = subprocess.Popen(argv, cwd=QROOT, env=ENV, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=subprocess.STDOUT,
                                 start_new_session=True)
        identity = proc(child.pid)
        record.update(pid=child.pid, process_start_ticks=None if identity is None else identity['start_ticks'])
        update('RUNNING', label, active_step=record)
        record['returncode'] = child.wait()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record.update(finished_utc=utc(), wall_seconds=time.monotonic() - start,
                  child_cpu_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime)
    update('RUNNING', label + '_EXITED', active_step=None, last_step=record)
    return record


def script_once(label, allow_partial=False):
    path, expected = SCRIPTS[label]
    if sha(path) != expected:
        raise Stop(label + ': fixed operational script SHA-256 differs')
    record = execute(label, ['python3', '-B', str(path)])
    if record['returncode'] != 0 and not allow_partial:
        raise Stop(label + ' exited ' + str(record['returncode']))
    if record['returncode'] != 0:
        state['known_failures'].append({'stage': label, 'returncode': record['returncode']})
    return record


def verify_registration(root, label, branch, repository, push_status, prefix):
    pushed = json_object(root / 'PUSH_RESULT.json')
    committed = json_object(root / 'REGISTRATION_COMMIT.json')
    commit = committed.get('commit')
    if isinstance(commit, str):
        state['candidate_commits'][label] = commit
    if (not isinstance(commit, str) or re.fullmatch(r'[0-9a-f]{40}', commit) is None
            or pushed.get('commit') != commit or pushed.get('status') != push_status
            or type(pushed.get('returncode')) is not int or pushed['returncode'] != 0
            or pushed.get('push_attempted') is not True
            or pushed.get('branch') != branch or committed.get('branch') != branch
            or committed.get('prefix') != prefix
            or committed.get('source_copy_checks_passed') is not True):
        raise Stop(label + ': registration metadata does not confirm the required push')
    if label == 'LAGRANGE_CHECK':
        if committed.get('parent') != CHECK_BASE or committed.get('approval') != CHECK_APPROVAL:
            raise Stop(label + ': registered parent/approval differs')
    elif committed.get('approval_commit') != E4_APPROVAL or committed.get('order_ruling_commit') != ORDER:
        raise Stop(label + ': registered approval/order ruling differs')
    ref = 'refs/heads/' + branch
    record = execute(label + '_REMOTE_VERIFY',
                     ['git', '-C', str(root / 'registration_checkout'), 'ls-remote',
                      '--exit-code', '--heads', repository, ref])
    if record['returncode'] != 0:
        raise Stop(label + ': one remote verification failed; no retry')
    lines = [line.split() for line in Path(record['log']).read_text().splitlines() if line.strip()]
    if lines != [[commit, ref]]:
        raise Stop(label + ': remote target does not equal the created commit; no retry')
    state['commits'][label] = commit
    state['registration_statuses'][label] = 'REMOTE_VERIFIED'
    update('RUNNING', label + '_REGISTERED', registered_commit=commit)
    return commit


def prepare_e4_predecessor(commit):
    if any(path.exists() for path in (
            EROOT / 'RUN_STARTED.json', EROOT / 'OPERATOR_RESULT.json',
            EROOT / 'bench', EROOT / 'e4_output',
            EROOT / 'EQUATOR_SHAPE_ST_IMPLEMENTATION/build')):
        raise Stop('E4 RUN2 working directory already has execution artifacts')
    active = scoped_processes([CROOT, EROOT], global_names=True)
    if active:
        raise Stop('research processes still active before E4: ' + json.dumps(active))
    predecessor = {
        'stage': 'LAGRANGE_CHECK', 'repository': 'cotaxxxx/GeoEnclosure',
        'branch': CHECK_BRANCH, 'commit': commit, 'registration_complete': True,
        'order_decision': ORDER_DECISION, 'order_ruling_commit': ORDER,
        'user_order_text': USER_CHOICE, 'e4_execution_approval': E4_APPROVAL,
        'remote_verified_utc': utc(),
    }
    new_json(EROOT / 'PRECEDING_STAGE_REGISTRATION.json', predecessor)
    memory = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, value = line.split(':', 1)
        if key in {'MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'}:
            memory[key] = value.strip()
    preflight = {
        'schema': 'approved_sequence_e4_post_check_preflight_v1', 'checked_utc': utc(),
        'preceding_stage_registration': predecessor,
        'preceding_stage_registration_sha256': sha(EROOT / 'PRECEDING_STAGE_REGISTRATION.json'),
        'host': platform.node(), 'platform': platform.platform(), 'cpu_count': os.cpu_count(),
        'cpu_affinity': sorted(os.sched_getaffinity(0)), 'load_average': list(os.getloadavg()),
        'memory': memory, 'disk_usage_bytes': dict(shutil.disk_usage(EROOT)._asdict()),
        'scanned_roots': [str(CROOT), str(EROOT)],
        'global_research_script_names': sorted(RESEARCH_NAMES),
        'active_research_processes': active, 'supervisor_pid_excluded': os.getpid(),
        'receipt_helper_sha256': sha(EROOT / 'bench_receipt_record_run2.py'),
        'e4_operator_script_sha256': sha(SCRIPTS['E4_OPERATOR'][0]),
        'no_new_time_or_memory_limit': True,
    }
    new_json(EROOT / 'OPERATOR_PREFLIGHT.json', preflight)
    update('RUNNING', 'E4_PREDECESSOR_AND_PREFLIGHT_RECORDED')


def preserve_controller_snapshot(operator_record):
    """Freeze controller bytes and a metadata-only snapshot before packaging."""
    source = Path(__file__).resolve().read_bytes()
    source_hash = hashlib.sha256(source).hexdigest()
    if source_hash != state['controller_source_sha256']:
        raise Stop('controller source changed after sequence startup')
    with (EROOT / 'SEQUENCE_CONTROLLER_SOURCE.txt').open('xb') as stream:
        stream.write(source)
        stream.flush()
        os.fsync(stream.fileno())
    new_json(EROOT / 'SEQUENCE_CONTROL_RECORD.json', {
        'schema': 'approved_sequence_e4_frozen_controller_v1', 'frozen_utc': utc(),
        'controller_source_sha256': source_hash,
        'controller_source': 'SEQUENCE_CONTROLLER_SOURCE.txt',
        'order_ruling_commit': ORDER, 'e4_execution_approval': E4_APPROVAL,
        'user_order_text': USER_CHOICE, 'commits': state['commits'],
        'operator_statuses': state['operator_statuses'],
        'e4_operator_record': operator_record,
        'known_failures': state['known_failures'],
        'no_live_supervisor_logs_copied': True, 'automatic_retry': False,
    })


def main():
    QROOT.mkdir(parents=True, exist_ok=True)
    os.chdir(QROOT)
    for name in ('SEQUENCE_STARTED.json', 'SEQUENCE_RESULT.json', 'SEQUENCE_EVENTS.jsonl', 'SEQUENCE_STATUS.json'):
        if (QROOT / name).exists():
            raise SystemExit('STOP: prior sequence artifact exists; no restart: ' + name)
    identity = proc(os.getpid())
    started = utc()
    controller_hash = sha(Path(__file__).resolve())
    new_json(QROOT / 'SEQUENCE_STARTED.json', {
        'schema': 'approved_sequence_latch_v1', 'pid': os.getpid(),
        'process_start_ticks': identity['start_ticks'], 'started_utc': started,
        'single_execution_latch': True, 'order_ruling_commit': ORDER,
        'script_sha256': controller_hash,
    })
    state.update(schema='approved_sequence_v1', started_utc=started,
                 pid=os.getpid(), process_start_ticks=identity['start_ticks'],
                 order_ruling_commit=ORDER, e4_execution_approval=E4_APPROVAL,
                 user_order_text=USER_CHOICE, commits={}, candidate_commits={},
                 registration_statuses={}, operator_statuses={}, steps=[], known_failures=[],
                 controller_source_sha256=controller_hash,
                 automatic_retry=False, source_settings_changed=False,
                 scientific_adoption='PENDING_CHAT_AND_JUDGE')
    before = time.monotonic()
    success = False
    try:
        for path, expected in SCRIPTS.values():
            if sha(path) != expected:
                raise Stop('prepared operational script identity differs: ' + str(path))
        update('RUNNING', 'SEQUENCE_STARTED')
        await_final_operator(CROOT, 'LAGRANGE_CHECK')
        script_once('CHECK_PACKAGE')
        script_once('CHECK_REGISTER')
        commit = verify_registration(CROOT, 'LAGRANGE_CHECK', CHECK_BRANCH, CHECK_REPO,
                                     'CREATED', 'examples/lagrange-points/results')
        prepare_e4_predecessor(commit)
        run = script_once('E4_OPERATOR', allow_partial=True)
        operator_record = await_final_operator(EROOT, 'E4_RUN2', run['pid'], run['process_start_ticks'])
        preserve_controller_snapshot(operator_record)
        script_once('E4_PACKAGE')
        script_once('E4_REGISTER')
        verify_registration(EROOT, 'E4_RUN2', E4_BRANCH, E4_REPO, 'PUSHED',
                            'evidence/dig/2026-12-08/SHAPE_ST_E4_PC_RESULT_RUN2')
        success = True
    except (Stop, OSError, ValueError, TypeError, KeyError, IndexError, KeyboardInterrupt) as exc:
        state['known_failures'].append({'stage': state.get('stage'),
                                        'error': type(exc).__name__ + ': ' + str(exc)})
    finally:
        update('COMPLETED' if success else 'PARTIAL', 'SEQUENCE_FINISHED',
               finished_utc=utc(), wall_seconds=time.monotonic() - before,
               both_results_registered=success,
               stop_policy='No signals, retries, restarts, or settings changes; preserve all artifacts')
        new_json(QROOT / 'SEQUENCE_RESULT.json', state)
    return 0 if success else 2


if __name__ == '__main__':
    raise SystemExit(main())
