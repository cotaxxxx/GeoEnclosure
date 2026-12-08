#!/usr/bin/env python3
"""Copy a finished, approved primary Lagrange run; never execute numerical code.

All source files are read only.  The only child command is sha256sum -c.
The destination must not exist.  A failed registration check preserves the copy,
reports its own status, and never changes the recorded computation status.
"""
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tarfile


ROOT = Path('/home/daybreak/LAGRANGE_PRIMARY_20261208_73875f0')
BUNDLE = ROOT / 'bundle'
OUTPUT = ROOT / 'output'
DEST = ROOT / 'registration_checkout/examples/lagrange-points/results'
PIN = '803a235412cf129f972c2913f4c5abed9ec149a6'
APPROVAL = '73875f005b8692936571c454658dee456b4ae332'
APPROVAL_NAME = 'JUDGE_APPROVAL_LAGRANGE_RUNS_20261208.md'
APPROVAL_BLOB = '0ae62fbf9fbcd401c85ae2f51b736d223d0e41d8'
BUNDLE_MANIFEST_BLOB = '515738719d2ab21b236ce73568b9ffe8b8efdef3'
VARIANTS = {'naive', 'ge'}
STATES = {'COVERED', 'BUDGET', 'UNRESOLVED', 'INCONSISTENT', 'PARTIAL'}
EXPECTED_STEPS = {'BUILD', 'SMOKE', 'MAIN', 'RESULT_HASH', 'VERIFY'}
ARCHIVE_NAME = 'output-originals.tar.gz'
ARCHIVE_PATH = ROOT / ARCHIVE_NAME
INLINE_LIMIT = 64 * 1024 * 1024
PART_BYTES = 64 * 1024 * 1024


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def git_blob_sha(path):
    digest = hashlib.sha1()
    digest.update(('blob ' + str(path.stat().st_size) + '\0').encode('ascii'))
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def relative_name(value):
    if not isinstance(value, str) or not value or '\\' in value or '\0' in value:
        raise ValueError('invalid relative file name: ' + repr(value))
    name = PurePosixPath(value)
    if name.is_absolute() or '..' in name.parts or name.as_posix() != value:
        raise ValueError('unsafe relative file name: ' + repr(value))
    return name


def original_file(path):
    """Accept only ordinary files beneath ROOT, with no symlink component."""
    rel = path.relative_to(ROOT)
    cursor = ROOT
    if cursor.is_symlink():
        raise ValueError('source root is a symlink')
    for component in rel.parts:
        cursor /= component
        if cursor.is_symlink():
            raise ValueError('symlink in source path: ' + str(cursor))
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('source is not an ordinary file: ' + str(path))
    return path


def load_required(path):
    original_file(path)
    with path.open(encoding='utf-8') as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError('expected a JSON object: ' + str(path))
    return value


def finished_sources():
    """Do not freeze an operator that is still writing its final event."""
    op = load_required(ROOT / 'OPERATOR_RESULT.json')
    started = load_required(ROOT / 'RUN_STARTED.json')
    original_file(ROOT / 'OPERATOR_EVENTS.jsonl')
    event_lines = (ROOT / 'OPERATOR_EVENTS.jsonl').read_text(encoding='utf-8').splitlines()
    if not event_lines or not event_lines[-1].strip():
        raise ValueError('operator event log has no final record')
    last = json.loads(event_lines[-1])
    if last.get('stage') != 'OPERATOR_FINISHED':
        raise ValueError('last operator event is not OPERATOR_FINISHED')
    if last.get('status') != op.get('status'):
        raise ValueError('final operator event and result status differ')
    steps = op.get('steps')
    if not isinstance(steps, list) or any(not isinstance(item, dict) for item in steps):
        raise ValueError('operator steps are not a list of objects')
    pids = [started.get('pid')]
    pids += [item['pid'] for item in steps if 'pid' in item]
    if op.get('current_child_pid') is not None:
        pids.append(op['current_child_pid'])
    if any(type(pid) is not int or pid <= 0 for pid in pids):
        raise ValueError('invalid recorded process ID')
    if not Path('/proc').is_dir():
        raise ValueError('/proc is required for the recorded-process exit check')
    remaining = [pid for pid in sorted(set(pids)) if Path('/proc', str(pid)).exists()]
    if remaining:
        raise ValueError('recorded processes still exist; do not package: ' + repr(remaining))
    return op, started, {'checked_utc': stamp(), 'operator_finished_is_last': True,
                         'recorded_pids': sorted(set(pids)), 'remaining_pids': []}


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write('\n')


def jst(value):
    if not isinstance(value, str):
        return '未記録'
    try:
        parsed = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            return value + '（タイムゾーン未記録）'
        return parsed.astimezone(datetime.timezone(datetime.timedelta(hours=9))).isoformat()
    except ValueError:
        return value


def cell(value):
    return str(value if value is not None else '未記録').replace('|', '\\|').replace('\n', ' ')


def main():
    op, started, process_check = finished_sources()
    prepared = load_required(ROOT / 'INPUT_IDENTITY.json')
    original_file(ROOT / 'operator_once.py')
    original_file(ROOT / 'package_result.py')
    if Path(__file__).resolve() != (ROOT / 'package_result.py').resolve():
        raise ValueError('run the registered ROOT/package_result.py, not another copy')
    if DEST.exists() or DEST.is_symlink():
        raise ValueError('registration destination already exists; no overwrite')
    if ARCHIVE_PATH.exists() or ARCHIVE_PATH.is_symlink():
        raise ValueError('archive work file already exists; no overwrite')
    # Avoid resolving a registration path through an unexpected symlink.
    cursor = ROOT
    for component in DEST.relative_to(ROOT).parts:
        cursor /= component
        if cursor.is_symlink():
            raise ValueError('symlink in registration destination: ' + str(cursor))
    DEST.mkdir(parents=True, exist_ok=False)
    checks, inventory, copied_paths = [], [], set()
    archive_members, archive_storage = [], None
    completed = op.get('status') == 'COMPLETED_PENDING_CHAT'
    steps = op['steps']
    main_completed = any(s.get('stage') == 'MAIN' and s.get('returncode') == 0 for s in steps)
    build_completed = any(s.get('stage') == 'BUILD' and s.get('returncode') == 0 for s in steps)
    verify_completed = any(s.get('stage') == 'VERIFY' and s.get('returncode') == 0 for s in steps)

    def note(kind, status, **detail):
        checks.append({'kind': kind, 'status': status, **detail})

    def expect(kind, observed, expected):
        note(kind, 'PASS' if observed == expected else 'MISMATCH',
             observed=observed, expected=expected)

    def absent(kind, path, required=False):
        note(kind, 'NOT_GENERATED', path=str(path), required=required)

    def copy(src, relative, required=False):
        relative_name(relative)
        if relative in copied_paths:
            raise ValueError('duplicate registration path: ' + relative)
        if not src.exists() and not src.is_symlink():
            absent('original_file', src, required)
            return
        try:
            original_file(src)
            before = src.stat()
            before_sha = sha(src)
            dst = DEST / relative
            dst.parent.mkdir(parents=True, exist_ok=True)
            with src.open('rb') as source, dst.open('xb') as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)
            shutil.copystat(src, dst, follow_symlinks=False)
            source_sha, target_sha = sha(src), sha(dst)
            after = src.stat()
            stable = (before_sha == source_sha == target_sha
                      and (before.st_size, before.st_mtime_ns, before.st_ino)
                      == (after.st_size, after.st_mtime_ns, after.st_ino))
            inventory.append({'registered_path': relative, 'source_path': str(src),
                              'bytes': dst.stat().st_size, 'sha256': target_sha,
                              'source_sha256_before': before_sha,
                              'source_sha256_after': source_sha,
                              'source_unchanged_and_copy_matches': stable})
            copied_paths.add(relative)
            if not stable:
                note('copy_integrity', 'MISMATCH', path=relative,
                     source_sha256_before=before_sha, source_sha256_after=source_sha,
                     copied_sha256=target_sha)
        except (OSError, ValueError) as error:
            note('copy_integrity', 'ERROR', path=relative, error=str(error))

    def copy_tree(src, prefix, required=False):
        if not src.exists() and not src.is_symlink():
            absent('original_directory', src, required)
            return
        if src.is_symlink() or not src.is_dir():
            note('original_directory', 'ERROR', path=str(src), error='not an ordinary directory')
            return
        # os.walk does not follow symlink directories; report them, never omit silently.
        def walk_error(error):
            note('original_directory', 'ERROR', path=str(error.filename), error=str(error))
        for current, directories, names in os.walk(src, followlinks=False, onerror=walk_error):
            current = Path(current)
            for name in sorted(directories):
                if (current / name).is_symlink():
                    note('original_directory', 'ERROR', path=str(current / name), error='symlink directory')
            directories[:] = sorted(name for name in directories if not (current / name).is_symlink())
            for name in sorted(names):
                path = current / name
                copy(path, prefix + '/' + path.relative_to(src).as_posix(), required=True)

    def archive_output():
        """Stream all output bytes into an archive and validate every member.

        The complete compressed work file stays in ROOT.  Only a small archive
        or fixed-size parts enter DEST.  Large raw originals never enter DEST.
        """
        if not OUTPUT.exists() and not OUTPUT.is_symlink():
            absent('original_directory', OUTPUT, main_completed or completed)
            return None
        if OUTPUT.is_symlink() or not OUTPUT.is_dir():
            note('original_directory', 'ERROR', path=str(OUTPUT), error='not an ordinary directory')
            return None
        sources = []
        def walk_error(error):
            note('archive_source_directory', 'ERROR', path=str(error.filename), error=str(error))
        for current, directories, names in os.walk(OUTPUT, followlinks=False, onerror=walk_error):
            current = Path(current)
            for name in sorted(directories):
                if (current / name).is_symlink():
                    note('archive_source_directory', 'ERROR', path=str(current / name), error='symlink directory')
            directories[:] = sorted(name for name in directories if not (current / name).is_symlink())
            for name in sorted(names):
                path = current / name
                try:
                    original_file(path)
                    relative = path.relative_to(OUTPUT).as_posix()
                    relative_name(relative)
                    sources.append((path, 'output/' + relative))
                except (OSError, ValueError) as error:
                    note('archive_source', 'ERROR', path=str(path), error=str(error))
        sources.sort(key=lambda item: item[1])
        with ARCHIVE_PATH.open('xb') as raw_archive:
            with gzip.GzipFile(filename='', mode='wb', fileobj=raw_archive,
                               compresslevel=9, mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.PAX_FORMAT) as archive:
                    for src, member_name in sources:
                        before = src.stat()
                        before_sha = sha(src)
                        info = tarfile.TarInfo(member_name)
                        info.size = before.st_size
                        info.mode = stat.S_IMODE(before.st_mode)
                        info.mtime = int(before.st_mtime)
                        info.uid = info.gid = 0
                        info.uname = info.gname = ''
                        with src.open('rb') as source:
                            archive.addfile(info, source)
                        after = src.stat()
                        after_sha = sha(src)
                        stable = (before_sha == after_sha
                                  and (before.st_size, before.st_mtime_ns, before.st_ino)
                                  == (after.st_size, after.st_mtime_ns, after.st_ino))
                        archive_members.append({
                            'member_path': member_name, 'source_path': str(src),
                            'bytes': before.st_size, 'sha256': before_sha,
                            'source_sha256_before': before_sha,
                            'source_sha256_after': after_sha,
                            'source_unchanged_during_archive': stable,
                            'inline_registered_path': member_name if before.st_size < INLINE_LIMIT else None})
                        if not stable:
                            note('archive_source_unchanged', 'MISMATCH', path=str(src))
        expected = {item['member_path']: item for item in archive_members}
        seen = set()
        with tarfile.open(ARCHIVE_PATH, mode='r|gz') as archive:
            for member in archive:
                if member.name in seen or member.name not in expected or not member.isfile():
                    note('archive_member', 'MISMATCH', path=member.name,
                         error='duplicate, unexpected, or non-regular archive member')
                    continue
                seen.add(member.name)
                item = expected[member.name]
                content = archive.extractfile(member)
                if content is None:
                    note('archive_member', 'ERROR', path=member.name, error='member stream missing')
                    continue
                digest = hashlib.sha256()
                count = 0
                with content:
                    for chunk in iter(lambda: content.read(1024 * 1024), b''):
                        digest.update(chunk)
                        count += len(chunk)
                item['verified_archive_sha256'] = digest.hexdigest()
                item['verified_archive_bytes'] = count
                item['archive_member_matches_original'] = (
                    count == member.size == item['bytes'] and digest.hexdigest() == item['sha256'])
                expect('archive_member:' + member.name, item['archive_member_matches_original'], True)
        expect('archive_member_path_set', sorted(seen), sorted(expected))
        # Inline copies are an aid to inspection; the archive contains ALL files.
        for item in archive_members:
            if item['inline_registered_path'] is not None:
                copy(Path(item['source_path']), item['inline_registered_path'], required=True)

        compressed_bytes = ARCHIVE_PATH.stat().st_size
        compressed_sha = sha(ARCHIVE_PATH)
        split = compressed_bytes > PART_BYTES
        registered = []
        remaining = compressed_bytes
        index = 1
        with ARCHIVE_PATH.open('rb') as source:
            while remaining:
                name = ARCHIVE_NAME + ('.part' + str(index).zfill(4) if split else '')
                size = min(PART_BYTES, remaining)
                part_digest = hashlib.sha256()
                written = 0
                with (DEST / name).open('xb') as target:
                    while written < size:
                        chunk = source.read(min(1024 * 1024, size - written))
                        if not chunk:
                            raise ValueError('unexpected EOF while copying archive storage')
                        target.write(chunk)
                        part_digest.update(chunk)
                        written += len(chunk)
                expect('archive_storage_file:' + name, sha(DEST / name), part_digest.hexdigest())
                registered.append({'registered_path': name, 'part': index,
                                   'bytes': written, 'sha256': part_digest.hexdigest()})
                remaining -= written
                index += 1
            expect('archive_source_has_no_extra_bytes', source.read(1) == b'', True)
        # Re-read actual stored files in order; do not trust the buffers used to write them.
        combined = hashlib.sha256()
        combined_bytes = 0
        for item in registered:
            with (DEST / item['registered_path']).open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    combined.update(chunk)
                    combined_bytes += len(chunk)
        expect('archive_storage_concatenated_sha256', combined.hexdigest(), compressed_sha)
        expect('archive_storage_concatenated_bytes', combined_bytes, compressed_bytes)
        expect('archive_work_file_unchanged', sha(ARCHIVE_PATH), compressed_sha)
        return {'schema': 'lagrange_primary_archive_storage_v1',
                'mode': 'fixed_size_parts' if split else 'single_archive',
                'archive_filename': ARCHIVE_NAME, 'archive_work_path': str(ARCHIVE_PATH),
                'archive_bytes': compressed_bytes, 'archive_sha256': compressed_sha,
                'part_size_bytes': PART_BYTES, 'inline_threshold_bytes': INLINE_LIMIT,
                'member_count': len(archive_members),
                'original_bytes': sum(item['bytes'] for item in archive_members),
                'registered_files': registered,
                'concatenated_registered_sha256': combined.hexdigest(),
                'verification': 'streamed archive members against source SHA-256; then re-read stored archive/parts'}

    # Preserve specified operator records, never a live packaging stdout/receipt.
    required_root = {'OPERATOR_RESULT.json', 'OPERATOR_EVENTS.jsonl', 'RUN_STARTED.json',
                     'INPUT_IDENTITY.json'}
    known_root = required_root | {'SMOKE_COMPARISON.json', 'BUILD_RUN.log', 'SMOKE_RUN.log',
                                 'RUN_STDOUT.log', 'RESULT_HASH_CHECK.log', 'VERIFY_RUN.log'}
    log_stages = {'BUILD_RUN.log': 'BUILD', 'SMOKE_RUN.log': 'SMOKE',
                  'RUN_STDOUT.log': 'MAIN', 'RESULT_HASH_CHECK.log': 'RESULT_HASH',
                  'VERIFY_RUN.log': 'VERIFY'}
    for item in steps:
        log_name = item.get('log')
        if log_name is None:
            continue
        try:
            if len(relative_name(log_name).parts) != 1:
                raise ValueError('operator log is not a top-level file')
            known_root.add(log_name)
        except (TypeError, ValueError) as error:
            note('operator_log_name', 'ERROR', observed=log_name, error=str(error))
    for name in sorted(known_root):
        required = name in required_root or any(s.get('stage') == log_stages.get(name)
                                                for s in steps if name in log_stages)
        copy(ROOT / name, name, required=required)
    copy(ROOT / 'operator_once.py', 'provenance/operator_once.py', required=True)
    copy(ROOT / 'package_result.py', 'provenance/package_result.py', required=True)
    copy_tree(BUNDLE / 'build', 'build', required=build_completed or completed)
    try:
        archive_storage = archive_output()
    except (OSError, ValueError, EOFError, tarfile.TarError) as error:
        note('archive_creation', 'ERROR', error=str(error))

    entries = prepared.get('files')
    if not isinstance(entries, list):
        note('prepared_files', 'ERROR', error='files is not a list')
        entries = []
    expect('prepared_file_count', len(entries), 19)
    source_names = set()
    for entry in entries:
        try:
            name = relative_name(entry['path']).as_posix()
            if not name.startswith(('bundle/', 'approved/')) or name in source_names:
                raise ValueError('unexpected or duplicate prepared file: ' + name)
            source_names.add(name)
            src = original_file(ROOT / name)
            expect('prepared_sha256:' + name, sha(src), entry.get('sha256'))
            expect('prepared_bytes:' + name, src.stat().st_size, entry.get('bytes'))
            expect('prepared_git_blob:' + name, git_blob_sha(src), entry.get('git_blob'))
            copy(src, 'provenance/' + name, required=True)
        except (KeyError, TypeError, OSError, ValueError) as error:
            note('prepared_file', 'ERROR', entry=entry, error=str(error))
    for name, expected_blob in [('bundle/SHA256SUMS.txt', BUNDLE_MANIFEST_BLOB),
                                ('approved/' + APPROVAL_NAME, APPROVAL_BLOB)]:
        expect('prepared_required_path:' + name, name in source_names, True)
        try:
            expect('pinned_git_blob:' + name, git_blob_sha(original_file(ROOT / name)), expected_blob)
        except (OSError, ValueError) as error:
            note('pinned_git_blob:' + name, 'ERROR', error=str(error))

    def manifest_check(directory, name, required):
        path = directory / name
        if not path.is_file():
            absent('manifest', path, required)
            return
        try:
            original_file(path)
            before = sha(path)
            with (DEST / 'POSTRUN_HASH_CHECKS.log').open('ab') as log:
                log.write(('CHECK ' + str(path) + '\n').encode())
                log.flush()
                call = subprocess.run(['sha256sum', '-c', name], cwd=directory,
                                      stdout=log, stderr=subprocess.STDOUT, check=False)
            note('manifest', 'PASS' if call.returncode == 0 else 'MISMATCH', path=str(path),
                 argv=['sha256sum', '-c', name], returncode=call.returncode)
            expect('manifest_unchanged:' + str(path), sha(path), before)
        except (OSError, ValueError) as error:
            note('manifest', 'ERROR', path=str(path), error=str(error))

    # These commands only hash existing bytes.  No verifier, runner, or kernel is called.
    manifest_check(BUNDLE, 'SHA256SUMS.txt', required=True)
    manifest_check(OUTPUT, 'RESULT_SHA256SUMS.txt', required=main_completed or completed)

    def metadata(path, required=False):
        if not path.is_file():
            absent('metadata', path, required)
            return None
        try:
            return load_required(path)
        except (OSError, ValueError) as error:
            note('metadata', 'ERROR', path=str(path), error=str(error))
            return None

    for label, value in [('operator', op), ('input_identity', prepared), ('start_latch', started)]:
        expect(label + ':bundle_commit', value.get('bundle_commit'), PIN)
        key = 'approval' if label == 'start_latch' else 'judge_execution'
        expect(label + ':judge_execution', value.get(key), APPROVAL)
    expect('operator_status_known', isinstance(op.get('status'), str)
           and op['status'] in {'PARTIAL', 'COMPLETED_PENDING_CHAT'}, True)
    expect('single_execution_latch', started.get('single_execution_latch'), True)
    expect('no_reexecution', op.get('reexecution'), False)
    expect('operator_child_finalized', op.get('current_child_pid'), None)
    expect('main_limits', op.get('main_limits'),
           {'wall_seconds': 10800, 'rss_bytes': 8000000000, 'stop_signal': 'SIGINT_ONCE'})
    for name in EXPECTED_STEPS:
        count = sum(s.get('stage') == name for s in steps)
        expect('one_attempt_at_most:' + name, count <= 1, True)
    expect('known_stage_names', all(isinstance(s.get('stage'), str)
                                   and s['stage'] in EXPECTED_STEPS for s in steps), True)
    if completed:
        expect('completed_stage_order', [s.get('stage') for s in steps],
               ['BUILD', 'SMOKE', 'MAIN', 'RESULT_HASH', 'VERIFY'])
        expect('completed_exit_codes', all(s.get('returncode') == 0 for s in steps), True)

    build = metadata(BUNDLE / 'build/BUILD.json', required=build_completed or completed)
    run = metadata(OUTPUT / 'RUN.json', required=main_completed or completed)
    result = metadata(OUTPUT / 'RESULT.json', required=main_completed or completed)
    independent = metadata(OUTPUT / 'INDEPENDENT_CHECK.json', required=verify_completed or completed)
    smoke = metadata(ROOT / 'SMOKE_COMPARISON.json', required=completed)
    library = BUNDLE / 'build/liblagrange_kernel.so'
    kernel_sha = sha(library) if library.is_file() else None
    if build is not None:
        expect('build:lk_env', build.get('lk_env'), 15)
        expect('build:library_sha256', build.get('library_sha256'), kernel_sha)
        for key, path in [('source_sha256', BUNDLE / 'src/lagrange_kernel.c'),
                          ('sha256sums_sha256', BUNDLE / 'SHA256SUMS.txt'),
                          ('compile_log_sha256', BUNDLE / 'build/compile.log')]:
            if path.is_file():
                expect('build:' + key, build.get(key), sha(path))
            else:
                absent('build:' + key, path, required=build_completed or completed)
    if run is not None:
        expect('run:bundle_commit', run.get('bundle_commit'), PIN)
        expect('run:judge_execution', run.get('judge_execution'), APPROVAL)
        expect('run:lk_env', run.get('lk_env'), 15)
        expect('run:kernel_sha256', run.get('kernel_sha256'), kernel_sha)
        expect('run:build_library_sha256_matches', run.get('build_library_sha256_matches'), True)
        for key, path in [('runner_sha256', BUNDLE / 'run_case.py'),
                          ('inputs_sha256', OUTPUT / 'PLAN_INPUTS.json')]:
            if path.is_file():
                expect('run:' + key, run.get(key), sha(path))
            else:
                absent('run:' + key, path, required=main_completed or completed)
    for name in ['CLASSICAL.json', 'PLAN_INPUTS.json', 'BUILD.json', 'run.log']:
        if not (OUTPUT / name).is_file():
            absent('finalized_output', OUTPUT / name, required=main_completed or completed)
    if (OUTPUT / 'BUILD.json').is_file() and (BUNDLE / 'build/BUILD.json').is_file():
        expect('output_build_copy', sha(OUTPUT / 'BUILD.json'), sha(BUNDLE / 'build/BUILD.json'))
    if (OUTPUT / 'PLAN_INPUTS.json').is_file() and (BUNDLE / 'PLAN_INPUTS.json').is_file():
        expect('fixed_input_copy', sha(OUTPUT / 'PLAN_INPUTS.json'), sha(BUNDLE / 'PLAN_INPUTS.json'))
    variant_states = {}
    if result is not None:
        expect('result:state', result.get('state'), 'DIAGNOSTIC_ONLY')
        versions = result.get('versions')
        expect('result:variant_keys', sorted(versions) if isinstance(versions, dict) else None,
               sorted(VARIANTS))
        if isinstance(versions, dict):
            for name, value in versions.items():
                if not isinstance(value, dict):
                    note('result:variant:' + name, 'ERROR', error='variant is not an object')
                    continue
                fields = {key: value.get(key) for key in ['status', 'slabs_done', 'slabs_planned']}
                variant_states[name] = fields
                expect('result:known_status:' + name,
                       isinstance(fields['status'], str) and fields['status'] in STATES, True)
                done, planned = fields['slabs_done'], fields['slabs_planned']
                expect('result:slab_counts:' + name,
                       type(done) is int and type(planned) is int and 0 <= done <= planned, True)
        if run is not None:
            expect('result:inputs_sha256', result.get('inputs_sha256'), run.get('inputs_sha256'))
        if op.get('variant_states'):
            expect('operator_variant_metadata', op['variant_states'], variant_states)
    agreement = independent.get('agreement') if independent is not None else None
    if independent is not None:
        expect('independent:agreement_is_boolean', type(agreement) is bool, True)
        expect('independent:state', independent.get('state'), 'DIAGNOSTIC_ONLY')
        if verify_completed:
            expect('verify_exit_zero_agreement', agreement, True)
    if smoke is not None:
        expect('smoke:approval', smoke.get('approval'), APPROVAL)
        expect('smoke:digest_is_gate', smoke.get('digest_is_gate'), False)
        expect('smoke:cpu_seconds_excluded', smoke.get('cpu_seconds_excluded'), True)
        if any(s.get('stage') == 'MAIN' for s in steps):
            expect('smoke:main_gate', smoke.get('status'), 'MATCH')
            expect('smoke:all_ok', smoke.get('all_ok_line'), True)

    # Check all original copied bytes again without reading mathematical values.
    for item in inventory:
        src = Path(item['source_path'])
        dst = DEST / item['registered_path']
        try:
            expect('frozen_copy:' + item['registered_path'],
                   sha(original_file(src)) == sha(dst) == item['sha256'], True)
        except (OSError, ValueError) as error:
            note('frozen_copy', 'ERROR', path=item['registered_path'], error=str(error))
    # Large raw files have archive entries, not fictitious inline destinations.
    for item in archive_members:
        try:
            expect('frozen_archive_source:' + item['member_path'],
                   sha(original_file(Path(item['source_path']))), item['sha256'])
        except (OSError, ValueError) as error:
            note('frozen_archive_source', 'ERROR', path=item['member_path'], error=str(error))
    if archive_storage is not None:
        expect('output_source_path_set_after_copy',
               sorted('output/' + path.relative_to(OUTPUT).as_posix()
                      for path in OUTPUT.rglob('*') if path.is_file()),
               sorted(item['member_path'] for item in archive_members))
        for item in archive_storage['registered_files']:
            expect('frozen_archive_storage:' + item['registered_path'],
                   sha(DEST / item['registered_path']), item['sha256'])
        expect('no_oversized_registered_archive_files',
               all(item['bytes'] <= PART_BYTES for item in archive_storage['registered_files']), True)
        expect('no_large_output_original_inline',
               all(not (DEST / item['member_path']).exists()
                   for item in archive_members if item['bytes'] >= INLINE_LIMIT), True)
    # Reconfirm the terminal event and PID disappearance after the byte-copy phase.
    try:
        final_op, _, after_process_check = finished_sources()
        expect('operator_record_unchanged', final_op, op)
    except (OSError, ValueError) as error:
        after_process_check = {'error': str(error)}
        note('postcopy_process_exit', 'ERROR', error=str(error))

    missing = [c for c in checks if c['status'] == 'NOT_GENERATED']
    failures = [c for c in checks if c['status'] in {'MISMATCH', 'ERROR'}
                or (c['status'] == 'NOT_GENERATED' and c.get('required'))]
    registration_status = ('FAILED' if failures else
                           'PASS_WITH_NOT_GENERATED' if missing else 'PASS')
    write_json(DEST / 'ARCHIVE_MEMBERS.json',
               {'schema': 'lagrange_primary_archive_members_v1',
                'archive_filename': ARCHIVE_NAME,
                'archive_sha256': archive_storage['archive_sha256'] if archive_storage else None,
                'original_file_count': len(archive_members),
                'original_bytes': sum(item['bytes'] for item in archive_members),
                'all_member_hashes_match': bool(archive_storage is not None and all(
                    item.get('archive_member_matches_original')
                    and item.get('source_unchanged_during_archive') for item in archive_members)),
                'members': archive_members})
    write_json(DEST / 'ARCHIVE_STORAGE.json', archive_storage or
               {'status': 'NOT_GENERATED_OR_INCOMPLETE', 'details': 'See POSTRUN_IDENTITY_CHECKS.json'})
    write_json(DEST / 'RAW_COPY_INVENTORY.json',
               {'frozen_utc': stamp(), 'copied_original_files': len(inventory),
                'archived_original_files': len(archive_members),
                'unique_original_sources': len({item['source_path'] for item in inventory + archive_members}),
                'archive_members_record': 'ARCHIVE_MEMBERS.json',
                'files': inventory, 'not_generated': missing})
    write_json(DEST / 'POSTRUN_IDENTITY_CHECKS.json',
               {'registration_checks_status': registration_status, 'checks': checks,
                'process_exit_before_copy': process_check,
                'process_exit_after_copy': after_process_check,
                'scientific_recalculation_performed': False,
                'only_child_command': ['sha256sum', '-c', '<existing manifest>']})
    identity = {'schema': 'lagrange_primary_pc_result_registration_v1',
                'bundle_commit': PIN, 'judge_execution': APPROVAL,
                'source_role': 'primary', 'result_branch': 'dig/lagrange-points-primary-result-20261208',
                'operator_status': op.get('status'), 'operator_reason': op.get('reason'),
                'registration_checks_status': registration_status,
                'evidence_grade': 'DIAGNOSTIC_ONLY', 'scientific_judgment': 'PENDING_CHAT_AND_JUDGE',
                'started_utc': op.get('started_utc'), 'finished_utc': op.get('finished_utc'),
                'frozen_utc': stamp(), 'kernel_sha256': kernel_sha, 'variant_states': variant_states,
                'independent_agreement': agreement,
                'archive_storage': archive_storage,
                'main_limits': {'wall_seconds': 10800, 'rss_bytes': 8000000000,
                                'stop_signal': 'SIGINT_ONCE'},
                'scientific_code_executed_by_packager': False,
                'original_manifests_modified': False,
                'operator_source_sha256': sha(ROOT / 'operator_once.py'),
                'packager_source_sha256': sha(ROOT / 'package_result.py')}
    write_json(DEST / 'RUN_IDENTITY.json', identity)

    lines = [
        '# ラグランジュ点・正の束：研究 PC 結果（2026-12-08）', '',
        '**DIAGNOSTIC_ONLY。数学的な採否は chat の監査後、Judge が判断する。**', '',
        '実行状態：`' + cell(op.get('status')) + '`。原本登録の照合状態：`' + registration_status + '`。',
        'この二つは別の状態である。計算が BUDGET／UNRESOLVED／PARTIAL になったこと自体を、ファイル同一性の不一致へ読み替えない。', '',
        '## 固定した対象', '',
        '- 正の束：`' + PIN + '`（GeoEnclosure、`examples/lagrange-points/`）。',
        '- Judge 実行承認：`' + APPROVAL + '`。',
        '- 登録先の枝：`dig/lagrange-points-primary-result-20261208`。',
        '- 使用した計算核 SHA-256：`' + cell(kernel_sha) + '`。',
        '- 固定した束と承認文書の19ファイルは、取得時の SHA-256・Git blob・バイト数と照合し、`provenance/` に保存した。', '',
        '## 実行と停止条件', '',
        '- 開始（日本時間）：' + jst(op.get('started_utc')), 
        '- 終了（日本時間）：' + jst(op.get('finished_utc')),
        '- 操作全体の壁時計秒：' + cell(op.get('wall_seconds')),
        '- 主実行は一回。既定の naive → ge の順序、入力、分割、回数予算は変更していない。',
        '- 主実行の壁時計10800秒、または RSS 8,000,000,000 bytes超で、親監視から SIGINT を一回だけ送り、最終化を待つ。',
        '- 素朴版の BUDGET は予定された結果として記録し、予算を延ばさない。',
        '- 主実行の PARTIAL／INCONSISTENT／非0終了では、そのまま保全して報告する停止指示に沿い、追加の verify を起動しない運用とした。README に省略の条件が明記されているという意味ではない。',
        '- `OPERATOR_RESULT.json` の実行状態は変更していない。開始ラッチのPID、各段階のPIDの消滅と末尾の `OPERATOR_FINISHED` を確認してからコピーした。', '',
        '| 段階 | 終了コード | 壁時計秒 | 子CPU秒 |',
        '|---|---:|---:|---:|']
    for step in steps:
        lines.append('| ' + ' | '.join(cell(step.get(key)) for key in
                                     ['stage', 'returncode', 'wall_seconds', 'child_cpu_seconds']) + ' |')
    if op.get('reason'):
        lines += ['', '停止理由（操作記録の原文）：' + cell(op['reason'])]
    lines += ['', '## smoke の承認読み替え', '',
              '`smoke checks: all ok` と、HIGH・LOW × naive・ge の4行について、status、tests、tube segments、leaves、excluded、open boxes、open tube intervals、max depth の一致を進行条件とした。CPU秒は比較から除外した。',
              'gzip に依存する2つの digest は保存するが、登録値との一致は進行条件にしない。smoke に元から含まれる人工入力の再現性・中断・改変検出試験は、主実行の再実行ではない。', '']
    if smoke is None:
        lines += ['smoke 比較記録は未生成。存在する stdout／stderr と停止理由を保存した。']
    else:
        lines += ['- smoke 比較状態：`' + cell(smoke.get('status')) + '`。',
                  '- digest 比較の記録：`' + json.dumps(smoke.get('digest_matches'), ensure_ascii=False, sort_keys=True) + '`。',
                  '- 全4行と実際の出力は `SMOKE_COMPARISON.json`、`SMOKE_RUN.log` を参照。']
    lines += ['', '## 各版の記録', '',
              '| 版 | status | 完了した帯 | 予定の帯 |', '|---|---|---:|---:|']
    if variant_states:
        for name in ['naive', 'ge']:
            value = variant_states.get(name, {})
            lines.append('| ' + ' | '.join([name] + [cell(value.get(k)) for k in
                                                  ['status', 'slabs_done', 'slabs_planned']]) + ' |')
    else:
        lines += ['| naive | 未生成・判読不能 | 未記録 | 未記録 |',
                  '| ge | 未生成・判読不能 | 未記録 | 未記録 |']
    lines += ['', '`RESULT.json` に全体の status はない。最上位の `state=DIAGNOSTIC_ONLY` と、各版の状態を区別する。主実行の exit 0 だけを COVERED と読み替えない。', '',
              '## 束内の独立検査', '',
              '- `INDEPENDENT_CHECK.json` の最上位 `agreement`：`' + cell(agreement) + '`。',
              '- 束内の別コードによる読み直しであり、chat の監査や③の独立束と同一視しない。登録処理では、この検査も計算核も追加起動していない。',
              '- verify が追加した `INDEPENDENT_CHECK.json` が存在する場合は完全原本archiveに含め、64MiB未満の場合だけ閲覧用にも併記した。主実行が作った `output/RESULT_SHA256SUMS.txt` は変更していない。',
              '- `agreement=False` や読み直しの INCONSISTENT は検査の原記録として保存する。ファイルのコピー・ハッシュ照合の失敗とは別に記録する。', '',
              '## 保存した原本と登録確認', '',
              '- 主実行の完全な出力は `output-originals.tar.gz`（またはその固定64MiB parts）に、先頭ディレクトリ `output/` を保って保存した。空ファイル・未完の台帳も含む。',
              '- 閲覧用の `output/` には64MiB未満の原本だけを併記し、64MiB以上の単一原本は置かない。`build/` はビルドディレクトリ全体をコピーした。',
              '- 全archiveメンバーを展開せずストリームで読み、各メンバーのパス・バイト数・SHA-256が元原本と一致することを照合した。分割時は登録partsを順に読み直し、連結全体のSHA-256も照合した。',
              '- `ARCHIVE_MEMBERS.json` は全原本のパス・サイズ・SHA-256、`ARCHIVE_STORAGE.json` はarchive全体と各登録ファイルのサイズ・SHA-256を記録する。元の完全archiveは研究PCの作業先に保持する。',
              '- 操作・準備記録、smoke出力、主実行とverifyの標準出力／標準エラー、時刻・終了コードを保存した。未生成のファイルは新しい計算や代用ファイルで補っていない。',
              '- `provenance/operator_once.py` は研究PCで実際に使った運用ラッパー。`provenance/package_result.py` はこの登録処理のソース。',
              '- `RAW_COPY_INVENTORY.json` は取得元・保存先・バイト数・SHA-256 と未生成の記録。`POSTRUN_IDENTITY_CHECKS.json` は同一性・JSONメタデータの照合記録。',
              '- 登録時の子コマンドは既存マニフェストに対する `sha256sum -c` だけ。数学計算、verify、smoke、ビルド、Git操作は起動していない。',
              '- 登録ルートの `RESULT_SHA256SUMS.txt` は自身を除く全登録ファイルを列挙する。', '',
              '### 未生成と不一致', '',
              '- 未生成の記録数：' + str(len(missing)) + '。',
              '- 登録確認の失敗数（不一致・読取りエラー・必須ファイルの欠落）：' + str(len(failures)) + '。']
    if failures:
        lines += ['', '不一致があっても原本を消去・修正せず保全した。詳細は照合記録を参照。']
    lines += ['', '## 完全原本の復元', '']
    if archive_storage is not None:
        lines += ['- 原本ファイル数：' + str(archive_storage['member_count']) + '。',
                  '- 原本合計バイト数：' + str(archive_storage['original_bytes']) + '。',
                  '- 完全archiveのバイト数：' + str(archive_storage['archive_bytes']) + '。',
                  '- 完全archive SHA-256：`' + archive_storage['archive_sha256'] + '`。',
                  '- 登録形式：`' + archive_storage['mode'] + '`。', '',
                  '次を登録ディレクトリで順に実行する。まず登録ファイル、次にarchive全体、最後に復元した原本の一覧を照合する。復元はファイル操作だけで、科学計算やverifyは起動しない。', '',
                  '```bash', 'set -e', 'sha256sum -c RESULT_SHA256SUMS.txt']
        if archive_storage['mode'] == 'fixed_size_parts':
            lines += ['cat output-originals.tar.gz.part[0-9][0-9][0-9][0-9] > output-originals.tar.gz']
        lines += ["printf '%s  %s\\n' '" + archive_storage['archive_sha256']
                  + "' 'output-originals.tar.gz' | sha256sum -c -",
                  'tar -xzf output-originals.tar.gz',
                  '(cd output && sha256sum -c RESULT_SHA256SUMS.txt)', '```', '',
                  '復元時に `output/` へ併記した小原本を同じ内容で展開する。元マニフェストの作成後に追加された `INDEPENDENT_CHECK.json` がある場合もarchive内に保持し、そのハッシュは `ARCHIVE_MEMBERS.json` と外側の一覧で追跡できる。']
    else:
        lines += ['archiveは未生成または作成不完全。`POSTRUN_IDENTITY_CHECKS.json` と研究PCに残る原本を確認する。完全原本を登録できたとは扱わない。', '',
                  '```bash', 'sha256sum -c RESULT_SHA256SUMS.txt', '```']
    lines += ['', 'この確認のために、主実行・smoke・verifyを再起動する必要はない。', '']
    with (DEST / 'README.md').open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(lines))

    files = sorted(p for p in DEST.rglob('*') if p.is_file())
    manifest = DEST / 'RESULT_SHA256SUMS.txt'
    with manifest.open('x', encoding='utf-8') as stream:
        for path in files:
            stream.write(sha(path) + '  ' + path.relative_to(DEST).as_posix() + '\n')
    # Verify the final bytes in-process so no post-manifest file is introduced.
    final_bad = []
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        if sha(DEST / name) != digest:
            final_bad.append(name)
    report = {'destination': str(DEST), 'operator_status': op.get('status'),
              'registration_checks_status': registration_status,
              'copied_original_files': len(inventory), 'registered_files': len(files) + 1,
              'registered_bytes': sum(p.stat().st_size for p in files) + manifest.stat().st_size,
              'outer_manifest_sha256': sha(manifest), 'outer_manifest_mismatches': final_bad,
              'archive_storage': archive_storage,
              'archived_original_files': len(archive_members),
              'variant_states': variant_states, 'independent_agreement': agreement,
              'not_generated_count': len(missing), 'registration_failure_count': len(failures),
              'scientific_code_executed': False, 'git_operations_performed': False}
    print(json.dumps(report, ensure_ascii=False, sort_keys=True), flush=True)
    return 2 if failures or final_bad else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, TypeError, KeyError) as error:
        print('STOP: packaging failed without executing scientific code: ' + str(error), file=sys.stderr)
        raise SystemExit(2)
