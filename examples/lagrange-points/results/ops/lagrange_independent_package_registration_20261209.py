#!/usr/bin/env python3
"""Register saved III evidence, with the two sign ledgers retained on the PC.

Operational byte preservation only, under the 2026-12-09 Judge approval.
No scientific code is imported or run; no process is started or signalled;
no Git action, compression, archive creation, or deletion is performed.
The prior package/controller and all emitted scientific records stay unchanged.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time


ROOT = Path('/home/daybreak/LAGRANGE_CHECK_20261208_73875f0')
QROOT = Path('/home/daybreak/APPROVED_SEQUENCE_20261208')
CHECKOUT = ROOT / 'registration_checkout'
PREFIX = 'examples/lagrange-points/results'
DESTINATION = CHECKOUT / PREFIX
BASE_COMMIT = '3f173e8b8328a6a462a95049be9eff15dd2e1a7b'
BRANCH = 'dig/lagrange-points-check-result-20261208'
EXECUTION_APPROVAL = '73875f005b8692936571c454658dee456b4ae332'
REGISTRATION_APPROVAL = 'a83f248550b25cce3704de068aaaebd3f95641d5'
APPROVAL_REPOSITORY = 'cotaxxxx/experimental-mathematics-ai-collaboration'
APPROVAL_REPO_PATH = 'docs/lagrange_20261208/JUDGE_APPROVAL_LAGRANGE_CHECK_REGISTRATION_20261209.md'
APPROVAL_BLOB = '5241a7bb8a1c8bcd58ab02300293e7cfdcff8d21'
APPROVAL_FILE = ROOT / 'approved/JUDGE_APPROVAL_LAGRANGE_CHECK_REGISTRATION_20261209.md'
APPROVAL_IDENTITY = ROOT / 'approved/REGISTRATION_RESUME_APPROVAL_IDENTITY.json'
INPUT_ARCHIVE_SHA = '4566f89b9cd4082f1d2c90ad81953a0d5ba8029d357b84ccc775cc3fcf9e4c86'
CONTROLLER_SHA = '965b849136bccd5f17784f2eeb066fcb0a2a88050b3143b494d144f139f32e44'
MAX_REGISTERED_BYTES = 95 * 1024 * 1024
EXTERNAL_PATHS = {ROOT / 'independent-run' / variant / 'SIGN_LEDGER.jsonl'
                  for variant in ('naive', 'geo')}
START_RECORD = ROOT / 'REGISTRATION_PACKAGE_STARTED_20261209.json'
ERROR_RECORD = ROOT / 'REGISTRATION_PACKAGE_ERROR_20261209.json'
HASH_CACHE = {}


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def new_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def read_json(path):
    value = json.loads(path.read_text(encoding='utf-8'))
    if type(value) is not dict:
        raise ValueError('metadata must be a JSON object: ' + str(path))
    return value


def stat_signature(path):
    value = path.stat()
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns)


def sha256(path):
    signature = stat_signature(path)
    cached = HASH_CACHE.get(path)
    if cached is not None and cached[0] == signature:
        return cached[1]
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    if stat_signature(path) != signature:
        raise ValueError('source changed during byte hashing: ' + str(path))
    value = digest.hexdigest()
    HASH_CACHE[path] = (signature, value)
    return value


def process_record(pid):
    try:
        fields = Path('/proc', str(pid), 'stat').read_text().rsplit(')', 1)[1].split()
    except FileNotFoundError:
        return None
    return {'pid': pid, 'state': fields[0], 'start_ticks': int(fields[19])}


def require_recorded_pid_ended(record):
    pid = record.get('pid')
    if type(pid) is not int or pid <= 0:
        raise ValueError('recorded PID is invalid')
    current = process_record(pid)
    ticks = record.get('process_start_ticks', record.get('start_ticks'))
    if (current is not None and current['state'] not in ('Z', 'X')
            and (ticks is None or current['start_ticks'] == ticks)):
        raise ValueError('recorded calculation/control process is still active: ' + str(pid))


def safe_file(path, roots=(ROOT, QROOT)):
    if path.is_symlink() or not path.is_file():
        raise ValueError('source is not an ordinary file: ' + str(path))
    if not any(path.resolve().is_relative_to(root) for root in roots):
        raise ValueError('source leaves the authorized roots: ' + str(path))
    return path


def approval_identity():
    raw = safe_file(APPROVAL_FILE).read_bytes()
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
    if blob != APPROVAL_BLOB:
        raise ValueError('registration approval raw Git blob differs')
    identity = read_json(safe_file(APPROVAL_IDENTITY))
    expected = {'repository': APPROVAL_REPOSITORY, 'commit': REGISTRATION_APPROVAL,
                'path': APPROVAL_REPO_PATH, 'git_blob_sha1': APPROVAL_BLOB}
    if any(identity.get(key) != value for key, value in expected.items()):
        raise ValueError('registration approval identity differs')
    raw_sha = hashlib.sha256(raw).hexdigest()
    if 'document_sha256' in identity and identity['document_sha256'] != raw_sha:
        raise ValueError('registration approval SHA-256 differs')
    return {**expected, 'document_sha256': raw_sha}


def finalized_records():
    """Only known PID/stat checks; never enumerate or read /proc/<pid>/cwd."""
    op = read_json(safe_file(ROOT / 'OPERATOR_RESULT.json'))
    latch = read_json(safe_file(ROOT / 'RUN_STARTED.json'))
    require_recorded_pid_ended(latch)
    last = None
    for line in safe_file(ROOT / 'OPERATOR_EVENTS.jsonl').read_text(encoding='utf-8').splitlines():
        if line.strip():
            last = json.loads(line)
    if (type(last) is not dict or last.get('event') != 'OPERATOR_FINISHED'
            or last.get('status') != op.get('status')):
        raise ValueError('operator final records do not agree')
    for record in op.get('remaining_owned_processes', []):
        require_recorded_pid_ended(record)
    identity = op.get('identity', {})
    if (identity.get('bundle_commit') != BASE_COMMIT
            or identity.get('judge_execution_commit') != EXECUTION_APPROVAL):
        raise ValueError('operator fixed bundle or execution approval differs')
    stopped = read_json(safe_file(QROOT / 'SEQUENCE_RESULT.json'))
    status = read_json(safe_file(QROOT / 'SEQUENCE_STATUS.json'))
    sequence_latch = read_json(safe_file(QROOT / 'SEQUENCE_STARTED.json'))
    require_recorded_pid_ended(sequence_latch)
    if (stopped.get('status') != 'PARTIAL' or stopped.get('stage') != 'SEQUENCE_FINISHED'
            or status != stopped or stopped.get('steps') != []
            or stopped.get('commits') != {}):
        raise ValueError('prior stopped sequence does not match the registration-only resume')
    if not any('PermissionError' in row.get('error', '') and '/proc/5121/cwd' in row.get('error', '')
               for row in stopped.get('known_failures', [])):
        raise ValueError('expected original permission-error record is absent')
    controller = safe_file(QROOT / 'approved_sequence_after_check.py')
    if sha256(controller) != CONTROLLER_SHA or stopped.get('controller_source_sha256') != CONTROLLER_SHA:
        raise ValueError('stopped controller identity differs')
    return op, stopped


def verify_manifest_bytes(directory, name):
    path = directory / name
    if not path.exists():
        return {'manifest': str(path.relative_to(ROOT)), 'status': 'ABSENT', 'entries': 0}
    safe_file(path, (ROOT,))
    seen, errors = set(), []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        try:
            expected, relative = line.split('  ', 1)
            rel = Path(relative)
            target = directory / rel
            if (len(expected) != 64 or any(ch not in '0123456789abcdef' for ch in expected)
                    or rel.is_absolute() or '..' in rel.parts or relative in seen
                    or target.is_symlink() or not target.resolve().is_relative_to(directory.resolve())):
                raise ValueError('unsafe or malformed checksum entry')
            seen.add(relative)
            if not target.is_file() or sha256(target) != expected:
                raise ValueError('file missing or SHA-256 differs')
        except (OSError, ValueError) as exc:
            errors.append({'line': number, 'reason': str(exc)})
    return {'manifest': str(path.relative_to(ROOT)), 'status': 'VERIFIED' if not errors else 'MISMATCH',
            'entries': len(seen), 'errors': errors,
            'scope': 'original files on the research PC, including externally retained sign ledgers'}


def collect_entries():
    entries = {}
    live_inodes = set()
    for fd in (1, 2):
        try:
            value = os.fstat(fd)
            live_inodes.add((value.st_dev, value.st_ino))
        except OSError:
            pass

    def add(path, registered_path, allow_root_archive=False):
        safe_file(path)
        sig = stat_signature(path)
        if (sig[0], sig[1]) in live_inodes:
            return
        if registered_path in entries:
            raise ValueError('registered path collision: ' + registered_path)
        external = path in EXTERNAL_PATHS
        if 'SIGN_LEDGER' in path.name and not external:
            raise ValueError('unexpected sign-ledger copy: ' + str(path))
        digest = sha256(path)
        archive_suffix = path.name.endswith(('.tar', '.tar.gz', '.tgz', '.gz', '.zip'))
        if archive_suffix and (not allow_root_archive or digest != INPUT_ARCHIVE_SHA):
            raise ValueError('unexpected archive; no result archive may contain excluded ledgers: ' + str(path))
        if not external and sig[2] >= MAX_REGISTERED_BYTES:
            raise ValueError('unexpected large non-ledger file; no automatic split: ' + str(path))
        entries[registered_path] = {'source': path, 'registered_path': registered_path,
                                    'bytes': sig[2], 'signature': sig, 'sha256': digest,
                                    'storage': 'pc_only' if external else 'registered_exact_copy'}

    def tree(top, prefix, required=False):
        if not top.exists():
            if required:
                raise ValueError('required source directory is absent: ' + str(top))
            return
        if top.is_symlink() or not top.is_dir():
            raise ValueError('source directory is not ordinary: ' + str(top))
        for directory, dirs, files in os.walk(top, followlinks=False):
            current = Path(directory)
            for name in dirs:
                if (current / name).is_symlink():
                    raise ValueError('symlink source directory: ' + str(current / name))
            dirs.sort()
            for name in sorted(files):
                path = current / name
                add(path, prefix + '/' + path.relative_to(top).as_posix())

    tree(ROOT / 'independent-run', 'independent-run', True)
    tree(ROOT / 'classical-record', 'classical-record', True)
    tree(ROOT / 'approved', 'provenance/approved', True)
    bundle = ROOT / 'bundle'
    if not bundle.is_dir() or bundle.is_symlink():
        raise ValueError('fixed source/build bundle is absent')
    for child in sorted(bundle.iterdir()):
        target = 'build' if child.name == 'build' else 'provenance/bundle/' + child.name
        if child.is_dir():
            tree(child, target)
        else:
            add(child, target)
    for path in sorted(ROOT.iterdir()):
        if (not path.is_file() or path.name.startswith('.')
                or path.name.startswith('REGISTRATION_') or path.name == 'PUSH_RESULT.json'):
            continue
        prefix = 'provenance/' if path.name.endswith(('.tar.gz', '.tar.gz.sha256')) else 'ops/'
        add(path, prefix + path.name, allow_root_archive=True)
    add(START_RECORD, 'ops/' + START_RECORD.name)
    for name in ('SEQUENCE_STARTED.json', 'SEQUENCE_STATUS.json', 'SEQUENCE_RESULT.json',
                 'SEQUENCE_EVENTS.jsonl', 'approved_sequence_after_check.py'):
        add(QROOT / name, 'ops/stopped-sequence/' + name)
    result = [entries[name] for name in sorted(entries)]
    external = [row for row in result if row['storage'] == 'pc_only']
    if {row['source'] for row in external} != EXTERNAL_PATHS or len(external) != 2:
        raise ValueError('exactly the two original sign ledgers must remain external')
    external_hashes = {row['sha256'] for row in external}
    if any(row['storage'] != 'pc_only' and row['sha256'] in external_hashes for row in result):
        raise ValueError('a duplicate of an external sign ledger would be registered')
    return result


def package():
    started = utc()
    before_wall, before_cpu = time.monotonic(), time.process_time()
    if ROOT.is_symlink() or ROOT.resolve() != ROOT or QROOT.is_symlink() or QROOT.resolve() != QROOT:
        raise ValueError('authorized working roots may not be symlinks')
    if (CHECKOUT.exists() or (ROOT / 'REGISTRATION_PREPARED.json').exists()
            or (ROOT / 'REGISTRATION_COMMIT.json').exists() or START_RECORD.exists()):
        raise ValueError('registration state already exists; preserve it and do not retry')
    approval = approval_identity()
    op, stopped = finalized_records()
    new_json(START_RECORD, {'schema': 'lagrange_registration_package_20261209_v1',
             'started_utc': started, 'pid': os.getpid(), 'script_sha256': sha256(Path(__file__).resolve()),
             'registration_approval': approval, 'original_execution_approval': EXECUTION_APPROVAL,
             'scientific_code_run': False, 'git_actions': False, 'archives_created': False,
             'proc_cwd_scan_omitted': True,
             'process_check_change': 'No /proc/<pid>/cwd reads or global process walk; known recorded PID/stat and final-record checks retained'})
    manifest_specs = [(ROOT / 'bundle', 'SHA256SUMS.txt'),
                      (ROOT / 'independent-run', 'RESULT_SHA256SUMS.txt'),
                      (ROOT / 'classical-record', 'CLASSICAL_RECORD_SHA256SUMS.txt')]
    for variant in ('naive', 'geo'):
        manifest_specs.extend([(ROOT / 'independent-run' / variant, 'RESULT_SHA256SUMS.txt'),
                               (ROOT / 'independent-run' / variant, 'INDEPENDENT_CHECK_SHA256SUMS.txt')])
    source_checks = [verify_manifest_bytes(directory, name) for directory, name in manifest_specs]
    entries = collect_entries()
    DESTINATION.mkdir(parents=True, exist_ok=False)
    inventory, external = [], []
    for entry in entries:
        if stat_signature(entry['source']) != entry['signature']:
            raise ValueError('source changed after hashing: ' + str(entry['source']))
        relative = entry['source'].relative_to(ROOT if entry['source'].is_relative_to(ROOT) else QROOT).as_posix()
        row = {'source_path': str(entry['source']), 'source_root': str(ROOT if entry['source'].is_relative_to(ROOT) else QROOT),
               'source_relative_path': relative, 'bytes': entry['bytes'], 'sha256': entry['sha256'],
               'storage': entry['storage'], 'registered_path': None if entry['storage'] == 'pc_only' else entry['registered_path'],
               'original_result_relative_path': entry['registered_path']}
        if entry['storage'] == 'pc_only':
            row.update(retained_on_research_pc=True, included_in_git=False, included_in_archive=False,
                       registration_approval=REGISTRATION_APPROVAL)
            external.append(row)
        else:
            target = DESTINATION / entry['registered_path']
            target.parent.mkdir(parents=True, exist_ok=True)
            with entry['source'].open('rb') as source, target.open('xb') as destination:
                shutil.copyfileobj(source, destination, 1024 * 1024)
            if target.stat().st_size != entry['bytes'] or sha256(target) != entry['sha256']:
                raise ValueError('registered copy differs from source: ' + entry['registered_path'])
        if stat_signature(entry['source']) != entry['signature']:
            raise ValueError('source changed while preserving: ' + str(entry['source']))
        inventory.append(row)
    new_json(DESTINATION / 'EXTERNAL_SIGN_LEDGERS.json', {
        'schema': 'external_sign_ledgers_v1', 'registration_approval': REGISTRATION_APPROVAL,
        'storage_policy': 'Research PC originals only; register SHA-256, byte count, and original paths; no archive copies',
        'files': external, 'total_bytes': sum(row['bytes'] for row in external),
        'hashing_performed_on_pc': True, 'checked_utc': utc(), 'originals_deleted_or_modified': False})
    with (DESTINATION / 'EXTERNAL_SIGN_LEDGER_SHA256SUMS.txt').open('x', encoding='utf-8') as stream:
        for row in external:
            stream.write(row['sha256'] + '  ' + row['source_path'] + '\n')
    new_json(DESTINATION / 'RAW_SOURCE_INVENTORY.json', {
        'schema': 'lagrange_raw_source_inventory_external_ledgers_v1', 'frozen_utc': utc(), 'files': inventory,
        'source_files': len(inventory), 'source_bytes': sum(row['bytes'] for row in inventory),
        'direct_files_checked': len(inventory) - len(external), 'external_files_hashed': len(external),
        'external_bytes': sum(row['bytes'] for row in external), 'archives_created': False,
        'source_copy_checks_passed': True})
    with (DESTINATION / 'REGISTERED_SOURCE_SHA256SUMS.txt').open('x', encoding='utf-8') as stream:
        for row in inventory:
            if row['registered_path'] is not None:
                stream.write(row['sha256'] + '  ' + row['registered_path'] + '\n')
    new_json(DESTINATION / 'SOURCE_MANIFEST_CHECKS.json', {
        'checks': source_checks, 'checked_against': 'original files on the research PC',
        'note': 'Original inner manifests are copied unchanged and can reference PC-only SIGN_LEDGER.jsonl files. Their full verification requires those original files; the outer RESULT_SHA256SUMS.txt covers only the registered tree. Mismatches/absences are retained without altering original mathematical states.'})
    mismatches = [row for row in source_checks if row['status'] == 'MISMATCH']
    summary = {'schema': 1, 'operator_status': op['status'], 'operator_reason': op.get('reason'),
               'prior_sequence_status': stopped['status'], 'prior_sequence_known_failures': stopped.get('known_failures', []),
               'scientific_adoption': 'PENDING_CHAT_AND_JUDGE', 'bundle_parent_commit': BASE_COMMIT,
               'original_execution_approval': EXECUTION_APPROVAL, 'registration_approval': approval,
               'branch': BRANCH, 'prefix': PREFIX, 'source_copy_checks_passed': True,
               'source_files': len(inventory), 'direct_source_files': len(inventory) - 2,
               'external_sign_ledger_files': external, 'archives_created': False,
               'full_offline_reproduction_available_from_git': False, 'source_manifest_mismatches': mismatches,
               'proc_cwd_scan_omitted': True, 'known_recorded_pid_checks_retained': True,
               'reexecution': False, 'budget_extension': False, 'scientific_settings_changed': False,
               'started_utc': started, 'preservation_finished_utc': utc(),
               'preservation_cpu_seconds': time.process_time() - before_cpu,
               'preservation_wall_seconds': time.monotonic() - before_wall}
    new_json(DESTINATION / 'PRESERVATION_SUMMARY.json', summary)
    lines = [
        '# Independent Lagrange research-PC result registration', '',
        '**The two sign ledgers remain on the research PC. This Git tree is not a complete offline reproduction archive.**', '',
        '- Registration approval: `' + REGISTRATION_APPROVAL + '`.',
        '- Original execution approval: `' + EXECUTION_APPROVAL + '`.',
        '- Fixed independent bundle/base: `' + BASE_COMMIT + '`.',
        '- Result branch: `' + BRANCH + '`.',
        '- Original operator status: `' + op['status'] + '`; the stopped sequence status is `' + stopped['status'] + '`.',
        '- Both producer variants ended BUDGET at the fixed 2,000,000 evaluated-box limit. Their checker records are VERIFIED with mathematical_coverage=false. Full-domain coverage is incomplete.',
        '- No result status, calculation setting, budget, or emitted scientific file has been changed. No calculation or checker was rerun.', '',
        '## PC-only sign ledgers', '',
        '`EXTERNAL_SIGN_LEDGERS.json` lists the original absolute paths, exact byte counts and SHA-256 digests of both `SIGN_LEDGER.jsonl` files. They are retained on the PC and are neither copied to Git nor included in any result archive. No result archive was created.', '',
        '| Variant | Bytes | SHA-256 |', '|---|---:|---|',
    ]
    for row in external:
        variant = Path(row['source_path']).parent.name
        lines.append('| ' + variant + ' | ' + str(row['bytes']) + ' | `' + row['sha256'] + '` |')
    lines += ['', 'On the research PC, `sha256sum -c EXTERNAL_SIGN_LEDGER_SHA256SUMS.txt` checks these absolute original paths.', '',
        '## Registered evidence and byte verification', '',
        'Result JSON, root certificates, checker results, original SHA-256 manifests, classical comparison records, build records, approvals and operational sources/logs are copied exactly. `RAW_SOURCE_INVENTORY.json` distinguishes registered exact copies from PC-only originals.', '',
        'From this registered result directory:', '', '```bash', 'sha256sum -c RESULT_SHA256SUMS.txt', '```', '',
        'The outer manifest covers every registered file except itself. Original inner manifests are preserved unchanged; some reference the excluded sign ledgers and cannot be fully checked from this Git tree alone. Full certificate rechecking needs the PC-retained sign ledgers as well.', '',
        '## Stopped sequence and approved operational change', '',
        'The original sequence stopped at LAGRANGE_CHECK_FINISH with `PermissionError: /proc/5121/cwd` before packaging, registration or E4 RUN2. Its immutable records and original controller are under `ops/stopped-sequence/`.', '',
        'This packaging helper omits the failed global /proc/cwd inspection. It retains final-record agreement and checks only recorded operator/control/remaining-child PID identities via /proc/<pid>/stat. This is an operational registration change; no scientific code is executed.', '',
        'The earlier complete-archive packaging plan is superseded for this registration by the Judge-approved PC-only ledger policy. Old operational source files remain as provenance and are not instructions to rerun them.', '',
        '## Interpretation', '',
        'Preservation and registration success do not establish the five-point theorem. BUDGET and mathematical_coverage=false remain recorded. The Judge approval assigns mathematical interpretation to the primary result and chat audit; this independent run neither confirms nor refutes that full claim.', '',
    ]
    with (DESTINATION / 'README.md').open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(lines))
    files = sorted(path for path in DESTINATION.rglob('*') if path.is_file())
    if any('SIGN_LEDGER' in path.name and path.name not in {'EXTERNAL_SIGN_LEDGERS.json', 'EXTERNAL_SIGN_LEDGER_SHA256SUMS.txt'} for path in files):
        raise ValueError('unexpected sign-ledger artifact in registration tree')
    outer = DESTINATION / 'RESULT_SHA256SUMS.txt'
    with outer.open('x', encoding='utf-8') as stream:
        for path in files:
            if path.stat().st_size >= MAX_REGISTERED_BYTES:
                raise ValueError('registered file is unexpectedly large')
            stream.write(sha256(path) + '  ' + path.relative_to(DESTINATION).as_posix() + '\n')
    for line in outer.read_text(encoding='utf-8').splitlines():
        expected, relative = line.split('  ', 1)
        if sha256(DESTINATION / relative) != expected:
            raise ValueError('outer registered-copy hash mismatch')
    files.append(outer)
    prepared = {'schema': 1, 'status': 'READY', 'source_copy_checks_passed': True,
                'destination': str(DESTINATION), 'prefix': PREFIX, 'branch': BRANCH,
                'bundle_parent_commit': BASE_COMMIT, 'file_count': len(files),
                'total_bytes': sum(path.stat().st_size for path in files),
                'outer_manifest_sha256': sha256(outer), 'operator_status': op['status'],
                'registration_approval_commit': REGISTRATION_APPROVAL,
                'external_sign_ledger_count': 2, 'external_sign_ledger_bytes': sum(row['bytes'] for row in external),
                'archives_created': False, 'full_offline_reproduction_available_from_git': False,
                'source_manifest_status': 'MISMATCH' if mismatches else 'VERIFIED_OR_ABSENT',
                'source_manifest_mismatches': mismatches, 'prepared_utc': utc()}
    new_json(ROOT / 'REGISTRATION_PREPARED.json', prepared)
    print(json.dumps(prepared, sort_keys=True), flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(package())
    except BaseException as exc:
        if not isinstance(exc, SystemExit) or exc.code not in (None, 0):
            error = {'status': 'PACKAGING_PARTIAL', 'utc': utc(), 'error': type(exc).__name__ + ': ' + str(exc),
                     'originals_modified': False, 'mathematical_evaluation_performed': False,
                     'registration_approval': REGISTRATION_APPROVAL, 'automatic_retry': False}
            try:
                new_json(ERROR_RECORD, error)
            except (OSError, ValueError):
                pass
            print(json.dumps(error, sort_keys=True), file=sys.stderr, flush=True)
        raise
