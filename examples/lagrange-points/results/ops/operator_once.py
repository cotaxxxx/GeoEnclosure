#!/usr/bin/env python3
"""One authorized independent Lagrange PC run; operator orchestration only.

Local preparation: syntax inspection only. Do not import or execute locally.
PC layout (prepared by the operator, with no primary-bundle contents):
  ROOT/bundle/                         fixed 3f173e8... bundle, no prior build
  ROOT/LAGRANGE_POINTS_INDEPENDENT_CHECK_20261208.tar.gz
  ROOT/approved/JUDGE_APPROVAL_LAGRANGE_RUNS_20261208.md
  ROOT/lagrange_independent_classical_record.py
  ROOT/PREVIOUS_STAGE_REGISTRATION.json
The preceding-stage record contains full stage_1_registered_commit and
stage_2_registered_commit strings and pc_dedicated_and_equator_stopped: true.
Only commit IDs/declarations are read; preceding bundles/results are not read.

The producer and checker retain their internal frozen budgets. This wrapper
adds no scientific time, memory, box, depth, precision, or geometry limit.
On operator TERM/INT it forwards TERM once to the current command; the
comparison runner forwards TERM to its separately-sessioned run_case child.
After the prescribed 60-second preservation allowance, remaining owned
processes are killed and all subsequent computational steps are skipped.
"""

import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import signal
import subprocess
import sys
import time


ROOT = Path('/home/daybreak/LAGRANGE_CHECK_20261208_73875f0')
BUNDLE = ROOT / 'bundle'
OUTPUT = ROOT / 'independent-run'
CLASSICAL_OUTPUT = ROOT / 'classical-record'
ARCHIVE = ROOT / 'LAGRANGE_POINTS_INDEPENDENT_CHECK_20261208.tar.gz'
APPROVAL_FILE = ROOT / 'approved/JUDGE_APPROVAL_LAGRANGE_RUNS_20261208.md'
CLASSICAL_HELPER = ROOT / 'lagrange_independent_classical_record.py'
BUNDLE_COMMIT = '3f173e8b8328a6a462a95049be9eff15dd2e1a7b'
CHAT_AUDIT = '32a8c5ec5c71488709517918525b5351ae656f98'
JUDGE_APPROVAL = '73875f005b8692936571c454658dee456b4ae332'
ARCHIVE_SHA256 = '4566f89b9cd4082f1d2c90ad81953a0d5ba8029d357b84ccc775cc3fcf9e4c86'
APPROVAL_GIT_BLOB = '0ae62fbf9fbcd401c85ae2f51b736d223d0e41d8'
NONCONCURRENCY = 'operator verified equator E1–E4 stopped and PC dedicated'
DRAIN_SECONDS = 60


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('metadata JSON must be an object: ' + str(path))
    return value


def new_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def process_table():
    table = {}
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():
            continue
        try:
            # Fields after comm: state, ppid, pgrp, session, ... starttime.
            fields = (path / 'stat').read_text().rsplit(')', 1)[1].split()
            table[int(path.name)] = {
                'pid': int(path.name), 'state': fields[0], 'ppid': int(fields[1]),
                'pgrp': int(fields[2]), 'session': int(fields[3]), 'start_ticks': int(fields[19]),
            }
        except (OSError, ValueError, IndexError):
            pass
    return table


class StopPipeline(Exception):
    pass


class Operator:
    def __init__(self):
        self.rows = []
        self.requested_signal = None
        self.requested_utc = None
        self.active = None
        self.known = {}
        self.signal_events = []
        self.signals_sent = set()
        self.drain_started = None

    def emit(self, **row):
        item = {'utc': utc(), **row}
        with (ROOT / 'OPERATOR_EVENTS.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + '\n')
            stream.flush()
        try:
            print(json.dumps(item, ensure_ascii=False, sort_keys=True), flush=True)
        except BrokenPipeError:
            pass

    def request_stop(self, signum, _frame):
        if self.requested_signal is None:
            self.requested_signal = signum
            self.requested_utc = utc()

    def remember_descendants(self):
        table = process_table()
        frontier = {os.getpid()}
        visited = set(frontier)
        while frontier:
            children = {pid for pid, row in table.items()
                        if row['ppid'] in frontier and pid not in visited}
            # Traverse already-known children again in every snapshot: they
            # may have spawned new grandchildren in separate sessions.
            frontier = children
            visited.update(children)
            for pid in children:
                self.known[pid] = table[pid]
        return table

    def live_owned(self):
        table = self.remember_descendants()
        return [row for pid, row in table.items() if pid in self.known
                and row['start_ticks'] == self.known[pid]['start_ticks']
                and row['state'] not in ('Z', 'X')]

    def signal_owned(self, signum, rows, reason):
        sent = []
        current = process_table()
        for row in rows:
            signal_key = (row['pid'], row['start_ticks'], signum)
            if signal_key in self.signals_sent:
                continue
            actual = current.get(row['pid'])
            if (actual is None or actual['start_ticks'] != row['start_ticks']
                    or actual['state'] in ('Z', 'X')):
                continue
            try:
                os.kill(row['pid'], signum)
                sent.append(row['pid'])
                self.signals_sent.add(signal_key)
            except ProcessLookupError:
                pass
        if sent:
            event = {'signal': signal.Signals(signum).name, 'pids': sent, 'reason': reason}
            self.signal_events.append({'utc': utc(), **event})
            self.emit(event='SIGNAL', **event)

    def drain_remaining(self, reason, since=None):
        self.remember_descendants()
        live = self.live_owned()
        if not live:
            return []
        candidate = time.monotonic() if since is None else since
        self.drain_started = candidate if self.drain_started is None else min(candidate, self.drain_started)
        deadline = self.drain_started + DRAIN_SECONDS
        # The normal interrupt route already forwarded TERM to the parent.
        # If the parent died unexpectedly, terminate the known orphaned tree.
        if since is None:
            self.signal_owned(signal.SIGTERM, live, reason)
        while self.live_owned() and time.monotonic() < deadline:
            if self.active is not None:
                self.active.poll()
            time.sleep(0.1)
        live = self.live_owned()
        if live:
            self.signal_owned(signal.SIGKILL, live, reason + '; preservation allowance expired')
        if self.active is not None:
            try:
                self.active.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        return self.live_owned()

    def gate(self):
        if self.requested_signal is not None:
            raise StopPipeline('operator interruption; no subsequent calculation is permitted')

    def step(self, name, argv, log_name, cwd=BUNDLE, accepted=(0,)):
        self.gate()
        log_path = ROOT / log_name
        row = {'stage': name, 'argv': argv, 'cwd': str(cwd), 'log': log_name,
               'accepted_exit_codes': list(accepted), 'started_utc': utc()}
        self.rows.append(row)
        started = time.monotonic()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        forwarded_at = None
        self.emit(stage=name, event='START', argv=argv, cwd=str(cwd), log=log_name)
        try:
            with log_path.open('xb') as log:
                self.gate()
                self.active = subprocess.Popen(argv, cwd=cwd, stdout=log,
                                               stderr=subprocess.STDOUT, start_new_session=True)
                row['pid'] = self.active.pid
                self.remember_descendants()
                self.emit(stage=name, event='PID', pid=self.active.pid)
                while self.active.poll() is None:
                    self.remember_descendants()
                    if self.requested_signal is not None and forwarded_at is None:
                        forwarded_at = time.monotonic()
                        self.drain_started = forwarded_at if self.drain_started is None else min(forwarded_at, self.drain_started)
                        owned_parent = self.known.get(self.active.pid)
                        if owned_parent is not None:
                            self.signal_owned(signal.SIGTERM, [owned_parent], 'operator interruption forwarded to current command')
                    if forwarded_at is not None and time.monotonic() - forwarded_at >= DRAIN_SECONDS:
                        self.signal_owned(signal.SIGKILL, self.live_owned(), 'operator preservation allowance expired')
                    try:
                        self.active.wait(timeout=0.2)
                    except subprocess.TimeoutExpired:
                        pass
                row['returncode'] = self.active.returncode
                remaining = self.live_owned()
                if remaining:
                    row['remaining_owned_at_command_exit'] = remaining
                    row['remaining_owned_after_drain'] = self.drain_remaining('child remained after command exit', forwarded_at)
                    raise StopPipeline(name + ': owned child process remained at command exit')
        except BaseException as exc:
            row['error'] = type(exc).__name__ + ': ' + str(exc)
            if self.active is not None and self.active.poll() is None:
                row['remaining_owned_after_exception_drain'] = self.drain_remaining('operator step exception', forwarded_at)
                row['returncode'] = self.active.poll()
            raise
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            row.update(finished_utc=utc(), wall_seconds=time.monotonic() - started,
                       waited_children_cpu_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime)
            self.emit(stage=name, event='FINISH', returncode=row.get('returncode'),
                      wall_seconds=row['wall_seconds'], waited_children_cpu_seconds=row['waited_children_cpu_seconds'])
            self.active = None
        self.gate()
        if row.get('returncode') not in accepted:
            raise StopPipeline(name + ' exited ' + str(row.get('returncode')))
        return row['returncode']


def saved_outputs():
    result = {'comparison': {}, 'variants': {}}
    comparison_path = OUTPUT / 'COMPARISON.json'
    if comparison_path.is_file():
        try:
            value = read_json(comparison_path)
            result['comparison'] = {key: value.get(key) for key in
                                    ('status', 'variants', 'serial', 'comparison_execution_complete', 'independent_verification')}
        except (OSError, ValueError, TypeError) as exc:
            result['comparison'] = {'status': 'PARTIAL', 'metadata_error': str(exc)}
    else:
        result['comparison'] = {'status': 'PARTIAL', 'execution': 'NOT_STARTED_OR_NO_FINAL_RECORD'}
    for variant in ('naive', 'geo'):
        directory = OUTPUT / variant
        names = ('RUN.json', 'RESULT.json', 'ROOT_CERTIFICATES.jsonl', 'SIGN_LEDGER.jsonl',
                 'RESULT_SHA256SUMS.txt', 'INDEPENDENT_CHECK.json', 'INDEPENDENT_CHECK_SHA256SUMS.txt')
        row = {'directory_exists': directory.is_dir(), 'files_present': {name: (directory / name).is_file() for name in names}}
        if not directory.is_dir():
            row.update(status='PARTIAL', execution='NOT_STARTED')
        for name in ('RESULT.json', 'INDEPENDENT_CHECK.json'):
            path = directory / name
            if path.is_file():
                try:
                    value = read_json(path)
                    row[name] = {key: value.get(key) for key in
                                 ('status', 'certificate_status', 'mathematical_coverage', 'reason', 'counts', 'cpu_seconds', 'wall_seconds')}
                except (OSError, ValueError, TypeError) as exc:
                    row[name] = {'status': 'PARTIAL', 'metadata_error': str(exc)}
        result['variants'][variant] = row
    result['classical_record_exists'] = (CLASSICAL_OUTPUT / 'CLASSICAL_RECORD.json').is_file()
    return result


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    started = utc()
    started_mono, started_cpu = time.monotonic(), time.process_time()
    operator = Operator()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, operator.request_stop)
    # Exclusive latch: a second launch cannot overwrite the first run.
    try:
        new_json(ROOT / 'RUN_STARTED.json', {'started_utc': started, 'pid': os.getpid(),
                 'process_start_ticks': process_table()[os.getpid()]['start_ticks'],
                 'bundle_commit': BUNDLE_COMMIT, 'judge_approval': JUDGE_APPROVAL,
                 'operator_source_sha256': sha256(Path(__file__)), 'single_execution_latch': True})
    except FileExistsError:
        print('STOP: RUN_STARTED.json already exists; preserve the first execution.', file=sys.stderr)
        return 2
    status, reason = 'PARTIAL', None
    identity = {'bundle_commit': BUNDLE_COMMIT, 'chat_audit_commit': CHAT_AUDIT,
                'judge_execution_commit': JUDGE_APPROVAL, 'research_pc_used': True,
                'role': 'INDEPENDENT_CHECK', 'evidence_grade': 'DIAGNOSTIC_ONLY'}
    try:
        if not BUNDLE.is_dir() or (BUNDLE / 'build').exists() or OUTPUT.exists() or CLASSICAL_OUTPUT.exists():
            raise StopPipeline('fresh bundle/build/output conditions are not satisfied')
        previous = read_json(ROOT / 'PREVIOUS_STAGE_REGISTRATION.json')
        for field in ('stage_1_registered_commit', 'stage_2_registered_commit'):
            if re.fullmatch('[0-9a-f]{40}', previous.get(field, '')) is None:
                raise StopPipeline('missing full preceding registration commit: ' + field)
        if previous.get('pc_dedicated_and_equator_stopped') is not True:
            raise StopPipeline('preceding registration/nonconcurrency declaration is incomplete')
        if sha256(ARCHIVE) != ARCHIVE_SHA256:
            raise StopPipeline('fixed archive SHA-256 mismatch')
        approval_bytes = APPROVAL_FILE.read_bytes()
        approval_blob = hashlib.sha1(b'blob ' + str(len(approval_bytes)).encode() + b'\0' + approval_bytes).hexdigest()
        if approval_blob != APPROVAL_GIT_BLOB:
            raise StopPipeline('execution approval document identity mismatch')
        if not CLASSICAL_HELPER.is_file():
            raise StopPipeline('registered operator-side classical comparison helper is missing')
        identity.update(bundle_archive_sha256=ARCHIVE_SHA256, approval_document_git_blob=approval_blob,
                        approval_document_sha256=sha256(APPROVAL_FILE), previous_stage_registration=previous,
                        nonconcurrency_declaration=NONCONCURRENCY,
                        classical_helper_sha256=sha256(CLASSICAL_HELPER), operator_source_sha256=sha256(Path(__file__)),
                        bundle_manifest_sha256=sha256(BUNDLE / 'SHA256SUMS.txt'),
                        python_version=sys.version, platform=platform.platform(), hostname=platform.node(),
                        logical_cpus=os.cpu_count(), started_utc=started,
                        build_receipt_note='research_pc_used:false in the unmodified build receipt is a fixed producer field; this outer identity records the actual PC execution')
        new_json(ROOT / 'RUN_IDENTITY.json', identity)
        operator.emit(stage='IDENTITY', event='RECORDED', bundle_commit=BUNDLE_COMMIT, judge_approval=JUDGE_APPROVAL)
        operator.step('MANIFEST', ['sha256sum', '-c', 'SHA256SUMS.txt'], 'MANIFEST_CHECK.log')
        operator.step('PYTHON_VERSION', ['python3', '--version'], 'PYTHON_VERSION.log')
        operator.step('BUILD', ['bash', 'build.sh'], 'BUILD.log')
        operator.step('COMPARISON', ['python3', '-B', 'run_comparison.py', '--output', str(OUTPUT),
                      '--bundle-commit', BUNDLE_COMMIT, '--chat-audit', CHAT_AUDIT,
                      '--judge-approval', JUDGE_APPROVAL, '--nonconcurrency-declaration', NONCONCURRENCY], 'COMPARISON_RUN.log')
        comparison = read_json(OUTPUT / 'COMPARISON.json')
        if (comparison.get('serial') is not True or comparison.get('variant_order') != ['naive', 'geo']
                or comparison.get('comparison_execution_complete') is not True
                or comparison.get('status') not in ('COVERED', 'BUDGET', 'UNRESOLVED')):
            raise StopPipeline('comparison metadata is incomplete or inconsistent after exit zero')
        operator.step('COMPARISON_HASH', ['sha256sum', '-c', 'RESULT_SHA256SUMS.txt'],
                      'COMPARISON_HASH_CHECK.log', cwd=OUTPUT)
        for variant in ('naive', 'geo'):
            operator.gate()
            target = OUTPUT / variant
            if not target.is_dir() or not (target / 'RESULT.json').is_file():
                raise StopPipeline(variant + ': missing variant result; no verification is started')
            operator.step(variant.upper() + '_RESULT_HASH', ['sha256sum', '-c', 'RESULT_SHA256SUMS.txt'],
                          variant + '_RESULT_HASH_CHECK.log', cwd=target)
            code = operator.step(variant.upper() + '_INDEPENDENT_CHECK',
                                 ['python3', '-I', '-B', str(BUNDLE / 'verify_certificate.py'), str(target)],
                                 variant + '_INDEPENDENT_CHECK.log', accepted=(0, 1))
            check = read_json(target / 'INDEPENDENT_CHECK.json')
            if (check.get('certificate_status') != 'VERIFIED'
                    or check.get('mathematical_coverage') is not (code == 0)):
                raise StopPipeline(variant + ': independent-check exit/metadata mismatch')
            operator.step(variant.upper() + '_CHECK_HASH', ['sha256sum', '-c', 'INDEPENDENT_CHECK_SHA256SUMS.txt'],
                          variant + '_INDEPENDENT_CHECK_HASH.log', cwd=target)
        operator.step('CLASSICAL_RECORD', ['python3', '-I', '-B', str(CLASSICAL_HELPER),
                      '--bundle-directory', str(BUNDLE), '--run-directory', str(OUTPUT),
                      '--output', str(CLASSICAL_OUTPUT)], 'CLASSICAL_RECORD.log', cwd=ROOT)
        operator.step('CLASSICAL_HASH', ['sha256sum', '-c', 'CLASSICAL_RECORD_SHA256SUMS.txt'],
                      'CLASSICAL_RECORD_HASH.log', cwd=CLASSICAL_OUTPUT)
        operator.gate()
        status = 'COMPLETED_PENDING_CHAT'
    except BaseException as exc:
        reason = type(exc).__name__ + ': ' + str(exc)
        operator.emit(event='STOP', status='PARTIAL', reason=reason)
    finally:
        remaining = operator.live_owned()
        if remaining:
            status = 'PARTIAL'
            reason = reason or 'owned processes remained at finalization'
            remaining = operator.drain_remaining('operator finalization')
        result = {'schema': 1, 'role': 'INDEPENDENT_CHECK', 'evidence_grade': 'DIAGNOSTIC_ONLY',
                  'status': status, 'reason': reason, 'started_utc': started, 'finished_utc': utc(),
                  'wall_seconds': time.monotonic() - started_mono, 'operator_cpu_seconds': time.process_time() - started_cpu,
                  'identity': identity, 'steps': operator.rows, 'saved_outputs': saved_outputs(),
                  'operator_signal': operator.requested_signal, 'operator_signal_utc': operator.requested_utc,
                  'signal_events': operator.signal_events, 'remaining_owned_processes': remaining,
                  'scientific_adoption': 'PENDING_CHAT_AND_JUDGE', 'reexecution': False,
                  'frozen_budgets_overridden': False, 'primary_bundle_or_results_read': False,
                  'sequential_stage': 3,
                  'interpretation': 'COMPLETED means the authorized operations finished; producer BUDGET/UNRESOLVED and checker exit 1 remain incomplete mathematical results'}
        planned = ('MANIFEST', 'PYTHON_VERSION', 'BUILD', 'COMPARISON', 'COMPARISON_HASH',
                   'NAIVE_RESULT_HASH', 'NAIVE_INDEPENDENT_CHECK', 'NAIVE_CHECK_HASH',
                   'GEO_RESULT_HASH', 'GEO_INDEPENDENT_CHECK', 'GEO_CHECK_HASH',
                   'CLASSICAL_RECORD', 'CLASSICAL_HASH')
        by_stage = {row['stage']: row for row in operator.rows}
        result['stage_execution_summary'] = [
            {'stage': name, 'execution': ('FINISHED' if by_stage[name].get('returncode') is not None else 'INCOMPLETE')
             if name in by_stage else 'NOT_RUN',
             'returncode': by_stage.get(name, {}).get('returncode'),
             'reason': by_stage.get(name, {}).get('error') if name in by_stage else reason}
            for name in planned]
        new_json(ROOT / 'OPERATOR_RESULT.json', result)
        operator.emit(event='OPERATOR_FINISHED', status=status, reason=reason)
    return 0 if status == 'COMPLETED_PENDING_CHAT' else 2


if __name__ == '__main__':
    sys.exit(main())
