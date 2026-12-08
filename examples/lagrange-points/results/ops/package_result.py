#!/usr/bin/env python3
"""Preserve the independent Lagrange PC originals; no numerical evaluation.

Operator-side packaging only. Local preparation permits AST inspection only.
Run on the PC only after the one-shot operator and all its descendants ended.
The complete raw payload is archived in <=95 MiB gzip-stream parts. Originals
smaller than 95 MiB are also copied directly at the registered relative paths;
larger originals remain byte-for-byte recoverable from the complete archive.
The source bundle, producer, verifier, plan and result files are never edited.
This script does not import them, start a process, or perform any Git action.
"""

import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import time


ROOT = Path('/home/daybreak/LAGRANGE_CHECK_20261208_73875f0')
CHECKOUT = ROOT / 'registration_checkout'
PREFIX = 'examples/lagrange-points/results'
DESTINATION = CHECKOUT / PREFIX
BASE_COMMIT = '3f173e8b8328a6a462a95049be9eff15dd2e1a7b'
BRANCH = 'dig/lagrange-points-check-result-20261208'
PART_BYTES = 95 * 1024 * 1024
ARCHIVE_BASENAME = 'LAGRANGE_INDEPENDENT_PC_RESULT.tar.gz'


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


def process_record(pid):
    try:
        fields = Path('/proc', str(pid), 'stat').read_text().rsplit(')', 1)[1].split()
        return {'pid': pid, 'state': fields[0], 'ppid': int(fields[1]),
                'start_ticks': int(fields[19])}
    except (OSError, ValueError, IndexError):
        return None


def active_scoped_calculations():
    """Inspect command names only for processes whose cwd is inside ROOT."""
    excluded = set()
    pid = os.getpid()
    while pid > 0 and pid not in excluded:
        excluded.add(pid)
        row = process_record(pid)
        if row is None:
            break
        pid = row['ppid']
    names = {'run_comparison.py', 'run_case.py', 'verify_certificate.py',
             'build_bundle.py', 'synthetic_checks.py',
             'lagrange_independent_operator_once.py', 'operator_once.py',
             'lagrange_independent_classical_record.py'}
    active = []
    for directory in Path('/proc').iterdir():
        if not directory.name.isdigit() or int(directory.name) in excluded:
            continue
        row = process_record(int(directory.name))
        if row is None or row['state'] in ('Z', 'X'):
            continue
        try:
            cwd = (directory / 'cwd').resolve()
            if not cwd.is_relative_to(ROOT):
                continue
            arguments = [(item.decode('utf-8', errors='replace'))
                         for item in (directory / 'cmdline').read_bytes().split(b'\0') if item]
            matched = sorted({Path(item).name for item in arguments} & names)
            if matched:
                active.append({'pid': row['pid'], 'start_ticks': row['start_ticks'],
                               'scripts': matched, 'cwd': str(cwd)})
        except OSError:
            continue
    return active


def verify_manifest_bytes(directory, name):
    """A byte-identity check only; no producer or certificate checker runs."""
    path = directory / name
    if (directory.is_symlink() or not directory.resolve().is_relative_to(ROOT)
            or path.is_symlink() or not path.resolve().is_relative_to(ROOT)):
        raise ValueError('manifest path leaves the dedicated independent root')
    if not path.is_file():
        return {'manifest': str(path.relative_to(ROOT)), 'status': 'ABSENT', 'entries': 0}
    seen, errors = set(), []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        try:
            expected, relative = line.split('  ', 1)
            rel = Path(relative)
            target = directory / rel
            if (len(expected) != 64 or any(c not in '0123456789abcdef' for c in expected)
                    or rel.is_absolute() or '..' in rel.parts or relative in seen
                    or target.is_symlink() or not target.resolve().is_relative_to(directory.resolve())):
                raise ValueError('unsafe or malformed checksum entry')
            seen.add(relative)
            if not target.is_file() or sha256(target) != expected:
                raise ValueError('file missing or SHA-256 differs')
        except (OSError, ValueError) as exc:
            errors.append({'line': number, 'reason': str(exc)})
    return {'manifest': str(path.relative_to(ROOT)), 'status': 'VERIFIED' if not errors else 'MISMATCH',
            'entries': len(seen), 'errors': errors}


def original_entries():
    """Enumerate only the dedicated independent-run root, never other runs."""
    entries = {}

    def register(path, archive_name):
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError('source path leaves the dedicated root: ' + str(path))
        if archive_name in entries:
            raise ValueError('registered path collision: ' + archive_name)
        if path.is_dir():
            kind = 'directory'
        elif path.is_file():
            kind = 'file'
        else:
            raise ValueError('nonregular source object: ' + str(path))
        stat = path.stat()
        entries[archive_name] = {'source': path, 'registered_path': archive_name, 'kind': kind,
                                 'size': stat.st_size if kind == 'file' else 0,
                                 'mtime_ns': stat.st_mtime_ns, 'device': stat.st_dev, 'inode': stat.st_ino,
                                 'sha256': sha256(path) if kind == 'file' else None}

    def tree(top, target_prefix):
        if not top.exists():
            return
        register(top, target_prefix)
        for path in sorted(top.rglob('*')):
            relative = path.relative_to(top).as_posix()
            register(path, target_prefix + '/' + relative)

    tree(ROOT / 'independent-run', 'independent-run')
    tree(ROOT / 'classical-record', 'classical-record')
    tree(ROOT / 'approved', 'provenance/approved')
    bundle = ROOT / 'bundle'
    if bundle.exists():
        for child in sorted(bundle.iterdir()):
            target = 'build' if child.name == 'build' else 'provenance/bundle/' + child.name
            if child.is_dir():
                tree(child, target)
            else:
                register(child, target)
    excluded = {'REGISTRATION_PREPARED.json', 'REGISTRATION_PACKAGE_ERROR.json'}
    for path in sorted(ROOT.iterdir()):
        if not path.is_file() or path.name in excluded or path.name.startswith('REGISTRATION_'):
            continue
        target = ('provenance/' if path.name.endswith(('.tar.gz', '.tar.gz.sha256')) else 'ops/') + path.name
        register(path, target)
    return [entries[key] for key in sorted(entries)]


def same_source_stat(entry):
    stat = entry['source'].stat()
    return (stat.st_size == entry['size'] and stat.st_mtime_ns == entry['mtime_ns']
            and stat.st_dev == entry['device'] and stat.st_ino == entry['inode'])


class HashReader:
    def __init__(self, stream):
        self.stream, self.digest, self.count = stream, hashlib.sha256(), 0

    def read(self, count=-1):
        data = self.stream.read(count)
        self.digest.update(data)
        self.count += len(data)
        return data


class SplitCompressedStream:
    def __init__(self, directory):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=False)
        self.stream = None
        self.current = None
        self.current_hash = None
        self.parts = []
        self.total = 0
        self.total_hash = hashlib.sha256()

    def finish_part(self):
        if self.stream is not None:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()
            self.current['sha256'] = self.current_hash.hexdigest()
            self.parts.append(self.current)
            self.stream, self.current, self.current_hash = None, None, None

    def start_part(self):
        name = ARCHIVE_BASENAME + f'.part{len(self.parts) + 1:04d}'
        self.stream = (self.directory / name).open('xb')
        self.current = {'path': 'archive/' + name, 'bytes': 0}
        self.current_hash = hashlib.sha256()

    def write(self, data):
        view = memoryview(data)
        size = len(view)
        offset = 0
        while offset < size:
            if self.stream is None:
                self.start_part()
            available = PART_BYTES - self.current['bytes']
            take = min(available, size - offset)
            piece = view[offset:offset + take]
            written = self.stream.write(piece)
            if written != take:
                raise OSError('short archive-part write')
            self.current_hash.update(piece)
            self.total_hash.update(piece)
            self.current['bytes'] += take
            self.total += take
            offset += take
            if self.current['bytes'] == PART_BYTES:
                self.finish_part()
        return size

    def tell(self):
        return self.total

    def flush(self):
        if self.stream is not None:
            self.stream.flush()

    def finish(self):
        self.finish_part()
        return {'format': 'one gzip-compressed tar stream split into consecutive byte parts',
                'archive_basename': ARCHIVE_BASENAME, 'part_byte_limit': PART_BYTES,
                'part_order': [part['path'] for part in self.parts], 'parts': self.parts,
                'total_compressed_bytes': self.total, 'concatenated_sha256': self.total_hash.hexdigest()}


def package():
    started = utc()
    before_wall, before_cpu = time.monotonic(), time.process_time()
    if DESTINATION.exists() or (ROOT / 'REGISTRATION_PREPARED.json').exists():
        raise ValueError('registration output already exists; preserve the first package')
    if ROOT.is_symlink() or ROOT.resolve() != ROOT:
        raise ValueError('dedicated independent root may not be a symlink')
    for name in ('OPERATOR_RESULT.json', 'RUN_STARTED.json', 'OPERATOR_EVENTS.jsonl'):
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError('operator metadata path leaves the dedicated root')
    operator_result = read_json(ROOT / 'OPERATOR_RESULT.json')
    latch = read_json(ROOT / 'RUN_STARTED.json')
    process = process_record(latch['pid'])
    if (process is not None and process['state'] not in ('Z', 'X')
            and (latch.get('process_start_ticks') is None
                 or process['start_ticks'] == latch['process_start_ticks'])):
        raise ValueError('operator process has not exited')
    scoped_active = active_scoped_calculations()
    if scoped_active:
        raise ValueError('scoped calculations are still active: ' + json.dumps(scoped_active, sort_keys=True))
    events = [json.loads(line) for line in (ROOT / 'OPERATOR_EVENTS.jsonl').read_text(encoding='utf-8').splitlines()]
    if not events or events[-1].get('event') != 'OPERATOR_FINISHED':
        raise ValueError('operator event log is not finalized')
    for process in operator_result.get('remaining_owned_processes', []):
        current = process_record(process['pid'])
        if (current is not None and current['start_ticks'] == process['start_ticks']
                and current['state'] not in ('Z', 'X')):
            raise ValueError('owned descendant is still alive; raw outputs are not frozen')
    if operator_result.get('identity', {}).get('bundle_commit') != BASE_COMMIT:
        raise ValueError('operator bundle identity differs from fixed independent base')
    manifest_specs = [(ROOT / 'bundle', 'SHA256SUMS.txt'),
                      (ROOT / 'independent-run', 'RESULT_SHA256SUMS.txt'),
                      (ROOT / 'classical-record', 'CLASSICAL_RECORD_SHA256SUMS.txt')]
    for variant in ('naive', 'geo'):
        manifest_specs.extend([(ROOT / 'independent-run' / variant, 'RESULT_SHA256SUMS.txt'),
                               (ROOT / 'independent-run' / variant, 'INDEPENDENT_CHECK_SHA256SUMS.txt')])
    source_hash_checks = [verify_manifest_bytes(directory, name) for directory, name in manifest_specs]
    entries = original_entries()
    if not entries:
        raise ValueError('no independent-run originals to preserve')
    DESTINATION.mkdir(parents=True, exist_ok=False)
    split = SplitCompressedStream(DESTINATION / 'archive')
    streamed_files = 0
    try:
        with gzip.GzipFile(filename='', mode='wb', fileobj=split, mtime=0) as compressor:
            with tarfile.open(fileobj=compressor, mode='w|') as archive:
                for entry in entries:
                    info = archive.gettarinfo(str(entry['source']), arcname=entry['registered_path'])
                    if entry['kind'] == 'directory':
                        archive.addfile(info)
                        continue
                    if (not info.isfile() or entry['source'].is_symlink()
                            or not same_source_stat(entry) or info.size != entry['size']):
                        raise ValueError('source changed before archival: ' + entry['registered_path'])
                    with entry['source'].open('rb') as stream:
                        checked = HashReader(stream)
                        archive.addfile(info, checked)
                    if (checked.count != entry['size'] or checked.digest.hexdigest() != entry['sha256']
                            or not same_source_stat(entry)):
                        raise ValueError('source changed while archiving: ' + entry['registered_path'])
                    streamed_files += 1
    finally:
        archive_info = split.finish()
    direct, archived_only, inventory = [], [], []
    for entry in entries:
        target = DESTINATION / entry['registered_path']
        if entry['kind'] == 'directory':
            target.mkdir(parents=True, exist_ok=True)
            continue
        storage = 'archive_only'
        if entry['size'] < PART_BYTES:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise ValueError('direct-copy destination collision: ' + entry['registered_path'])
            shutil.copy2(entry['source'], target)
            if sha256(target) != entry['sha256'] or not same_source_stat(entry):
                raise ValueError('direct copy differs from original: ' + entry['registered_path'])
            direct.append(entry['registered_path'])
            storage = 'direct_and_complete_archive'
        else:
            archived_only.append(entry['registered_path'])
        inventory.append({'source_path': str(entry['source']), 'source_relative_path': entry['source'].relative_to(ROOT).as_posix(),
                          'registered_path': entry['registered_path'], 'bytes': entry['size'],
                          'sha256': entry['sha256'], 'storage': storage})
    for part in archive_info['parts']:
        path = DESTINATION / part['path']
        if path.stat().st_size != part['bytes'] or sha256(path) != part['sha256'] or part['bytes'] > PART_BYTES:
            raise ValueError('archive-part byte/hash verification failed')
    new_json(DESTINATION / 'ARCHIVE_MANIFEST.json', archive_info)
    new_json(DESTINATION / 'RAW_SOURCE_INVENTORY.json', {'frozen_utc': utc(), 'files': inventory,
             'source_files': len(inventory), 'source_bytes': sum(row['bytes'] for row in inventory),
             'archived_original_files_checked': streamed_files, 'direct_files_checked': len(direct),
             'archive_only_large_files': archived_only, 'source_copy_checks_passed': True})
    with (DESTINATION / 'RAW_SOURCE_SHA256SUMS.txt').open('x', encoding='utf-8') as stream:
        for row in inventory:
            stream.write(row['sha256'] + '  ' + row['registered_path'] + '\n')
    new_json(DESTINATION / 'SOURCE_MANIFEST_CHECKS.json', {'checks': source_hash_checks,
             'note': 'ABSENT may be expected after PARTIAL; source mismatch is retained and does not alter raw files or producer status'})
    summary = {'schema': 1, 'operator_status': operator_result['status'], 'operator_reason': operator_result.get('reason'),
               'scientific_adoption': 'PENDING_CHAT_AND_JUDGE', 'bundle_parent_commit': BASE_COMMIT,
               'branch': BRANCH, 'prefix': PREFIX, 'source_copy_checks_passed': True,
               'source_files': len(inventory), 'direct_source_files': len(direct),
               'archive_only_large_files': archived_only, 'archive_parts': len(archive_info['parts']),
               'archive_concatenated_sha256': archive_info['concatenated_sha256'],
               'source_manifest_mismatches': [row for row in source_hash_checks if row['status'] == 'MISMATCH'],
               'started_utc': started, 'preservation_finished_utc': utc(),
               'preservation_cpu_seconds': time.process_time() - before_cpu,
               'preservation_wall_seconds': time.monotonic() - before_wall,
               'timing_scope': 'raw preservation and byte checks; excludes final small summary/readme/manifest writes'}
    new_json(DESTINATION / 'PRESERVATION_SUMMARY.json', summary)
    lines = [
        '# Independent Lagrange research-PC originals', '',
        '**Operator status: ' + operator_result['status'] + '. Scientific adoption remains with chat and Judge.**', '',
        '- Fixed independent bundle/base: `' + BASE_COMMIT + '`.',
        '- Result branch: `' + BRANCH + '`.',
        '- The complete raw payload is preserved in the ordered parts under `archive/`.',
        '- Original files smaller than 95 MiB are also present directly under `independent-run/`, `build/`, `classical-record/`, `ops/`, and `provenance/`.',
        '- Large originals are listed in `RAW_SOURCE_INVENTORY.json` as `archive_only`. Their complete original bytes remain in the archive; raw scientific files were not edited or split internally.',
        '- Empty files, partial records, missing-stage declarations, build records, execution logs, approvals, input identities, and operator sources are preserved when generated.',
        '- `ops/OPERATOR_RESULT.json` records steps, times, exit codes, signals, missing/unfinished stages, and original producer/checker statuses.',
        '- This packaging step performs byte hashing/copying only. It does not import or run numerical code, rerun a verifier, or issue Git commands.', '',
        '## Byte verification', '',
        'From this registered result directory:', '',
        '```bash', 'sha256sum -c RESULT_SHA256SUMS.txt', '```', '',
        'Concatenate archive parts in the exact order recorded in `ARCHIVE_MANIFEST.json`; numbered filenames sort in that order:', '',
        '```bash', 'cat archive/' + ARCHIVE_BASENAME + '.part* > /absolute/new/' + ARCHIVE_BASENAME, '```', '',
        'Expected concatenated archive SHA-256:', '', '```text', archive_info['concatenated_sha256'], '```', '',
        'Extract into a separate new directory. In that extracted directory, `sha256sum -c /absolute/registered/result/RAW_SOURCE_SHA256SUMS.txt` checks every original file.', '',
        'The outer `RESULT_SHA256SUMS.txt` covers every registered file except itself. Original inner manifests are retained unchanged.', '',
        '## Incomplete work', '',
        'BUDGET/UNRESOLVED and checker exit 1 are preserved as incomplete mathematical outcomes. PARTIAL/INCONSISTENT and checker exit 2 stop later calculations; unstarted stages remain explicitly recorded.',
        'Preservation success is not mathematical acceptance. See `SOURCE_MANIFEST_CHECKS.json` for original-manifest mismatches or expected absences.', '',
    ]
    (DESTINATION / 'README.md').write_text('\n'.join(lines), encoding='utf-8')
    files = sorted(path for path in DESTINATION.rglob('*') if path.is_file())
    outer = DESTINATION / 'RESULT_SHA256SUMS.txt'
    with outer.open('x', encoding='utf-8') as stream:
        for path in files:
            if path.stat().st_size >= 100 * 1024 * 1024:
                raise ValueError('registered blob reaches the GitHub 100 MiB boundary')
            stream.write(sha256(path) + '  ' + path.relative_to(DESTINATION).as_posix() + '\n')
    # Verify the outer inventory without invoking external commands.
    for line in outer.read_text(encoding='utf-8').splitlines():
        expected, relative = line.split('  ', 1)
        if sha256(DESTINATION / relative) != expected:
            raise ValueError('outer registered-copy hash mismatch')
    files.append(outer)
    prepared = {'schema': 1, 'status': 'READY', 'source_copy_checks_passed': True,
                'destination': str(DESTINATION), 'prefix': PREFIX, 'branch': BRANCH,
                'bundle_parent_commit': BASE_COMMIT, 'file_count': len(files),
                'total_bytes': sum(path.stat().st_size for path in files),
                'outer_manifest_sha256': sha256(outer), 'operator_status': operator_result['status'],
                'archive_concatenated_sha256': archive_info['concatenated_sha256'],
                'archive_parts': len(archive_info['parts']),
                'source_manifest_status': 'MISMATCH' if summary['source_manifest_mismatches'] else 'VERIFIED_OR_ABSENT',
                'source_manifest_mismatches': summary['source_manifest_mismatches'],
                'prepared_utc': utc()}
    new_json(ROOT / 'REGISTRATION_PREPARED.json', prepared)
    print(json.dumps(prepared, sort_keys=True), flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(package())
    except BaseException as exc:
        if not isinstance(exc, SystemExit) or exc.code not in (None, 0):
            error = {'status': 'PACKAGING_PARTIAL', 'utc': utc(), 'error': type(exc).__name__ + ': ' + str(exc),
                     'originals_modified': False, 'mathematical_evaluation_performed': False}
            try:
                new_json(ROOT / 'REGISTRATION_PACKAGE_ERROR.json', error)
            except (OSError, ValueError):
                pass
            print(json.dumps(error, sort_keys=True), file=sys.stderr, flush=True)
        raise
