#!/usr/bin/env python3
"""Re-sync the vendor snapshots recorded in sources.lock.json.

Selection comes from the lock through prepare_sources. --check compares each
recorded revision with upstream HEAD using git ls-remote and writes nothing.
--dry-run leaves vendor/ and the lock unchanged and does not take the writer
lock. A changed LICENSE or COPYING file is refused unless --accept-license-change
NAME is given. Each license file is hashed in bounded chunks; classification
uses only the first 64KiB, and the recorded digest covers the whole file.
Accepted unrecognized files record that digest instead of a stale SPDX id.
Sync builds a fresh checkout, does not reuse the installer source cache, and
removes that checkout on every exit. It never removes the published generation.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib


sys.dont_write_bytecode = True
TOOL_ROOT = Path(__file__).resolve().parent.parent
_LATEST = None
_INSTALL = None
FAULT = None
_VERSION_TEMPLATES = ('{version}', '{version}-source', '{version}-plugin', 'post-{version}-source')
_RECORDED_LICENSE = re.compile(
    r'(?<![A-Za-z0-9])(?:Apache-2\.0|BUSL-1\.1|GPL-3\.0|GPL-2\.0|BSD-3-Clause|BSD-2-Clause|0BSD|MIT|ISC|Unlicense)(?![A-Za-z0-9])')
_LICENSE_NAME = re.compile(r'^(LICENSE|COPYING|UNLICENSE)([.-].+)?$', re.IGNORECASE)


def tool_root():
    return TOOL_ROOT


def latest_module():
    """Load integrations/latest.py once, by path, the way the installer does."""
    global _LATEST
    if _LATEST is None:
        sys.path.insert(0, str(TOOL_ROOT / 'src'))
        from skill_roots import load
        _LATEST = load('vendor_sync_latest', TOOL_ROOT / 'integrations' / 'latest.py')
    return _LATEST


def install_module():
    """Load scripts/install.py once so verify_vendor stays the installer's check."""
    global _INSTALL
    latest_module()
    if _INSTALL is None:
        # Direct execution puts scripts/ on sys.path. Importing the file by path does not.
        sys.path.insert(0, str(TOOL_ROOT / 'scripts'))
        from skill_roots import load
        _INSTALL = load('vendor_sync_install', TOOL_ROOT / 'scripts' / 'install.py')
    return _INSTALL


def parse_args(argv):
    parser = argparse.ArgumentParser(description='Re-sync vendor snapshots from sources.lock.json.')
    parser.add_argument('--source', action='append', metavar='NAME',
                        help='Lock source to update. Repeat to select more than one. Default: every source.')
    parser.add_argument('--dry-run', action='store_true', help='Resolve upstream files without replacing vendor/ or the lock.')
    parser.add_argument('--check', action='store_true', help='Exit 1 when a lock revision differs from upstream HEAD. Write nothing.')
    parser.add_argument('--accept-license-change', action='append', metavar='NAME',
                        help='Record a new LICENSE or COPYING identity for NAME.')
    return parser.parse_args(argv)


def selected_names(lock, requested):
    sources = lock['sources']
    if not requested:
        return list(sources)
    missing = [name for name in requested if name not in sources]
    if missing:
        raise ValueError('Unknown source: ' + ', '.join(missing))
    wanted = set(requested)
    return [name for name in sources if name in wanted]


def remote_heads(urls):
    latest = latest_module()
    for url in urls:
        latest.validate_repository(url)

    def head(url):
        output = latest.run(['git', 'ls-remote', url + '.git', 'HEAD'])
        tokens = output.split()
        sha = tokens[0] if tokens else ''
        if not re.fullmatch(r'[0-9a-f]{40}', sha):
            raise ValueError(f'{url}: git ls-remote did not return a commit')
        return url, sha

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(head, urls))


def check(lock, names):
    urls = list(dict.fromkeys(lock['sources'][name]['repository'] for name in names))
    heads = remote_heads(urls)
    drift = False
    for name in names:
        source = lock['sources'][name]
        upstream = heads[source['repository']]
        if source.get('revision') != upstream:
            drift = True
            print(f"DRIFT {name} lock={source.get('revision')} upstream={upstream}")
    if drift:
        return 1
    print('ok')
    return 0


def version_candidates(tree):
    rels = ['VERSION', 'package.json', 'plugin.json', '.cursor-plugin/plugin.json', '.claude-plugin/plugin.json',
            'pyproject.toml', 'Cargo.toml']
    rels.extend(sorted(path.relative_to(tree).as_posix() for path in tree.glob('packages/*/package.json')))
    rels.extend(sorted(path.relative_to(tree).as_posix() for path in tree.rglob('plugin.json')))
    ordered = []
    seen = set()
    for rel in rels:
        if rel in seen or not (tree / rel).is_file():
            continue
        seen.add(rel)
        ordered.append(rel)
    return ordered


def cargo_package_version(text):
    match = re.search(r'(?ms)^\[package\](.*?)(?:^\[|\Z)', text)
    if not match:
        return None
    found = re.search(r'(?m)^version\s*=\s*"([^"]+)"', match.group(1))
    return found.group(1) if found else None


def parsed_version(path):
    name = path.name
    if name == 'VERSION':
        text = path.read_text(encoding='utf-8').strip()
        return text or None
    if name in ('package.json', 'plugin.json'):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            return None
        value = data.get('version') if isinstance(data, dict) else None
        return value.strip() if isinstance(value, str) and value.strip() else None
    if name == 'pyproject.toml':
        try:
            data = tomllib.loads(path.read_text(encoding='utf-8'))
        except tomllib.TOMLDecodeError:
            return None
        project = data.get('project')
        value = project.get('version') if isinstance(project, dict) else None
        return value if isinstance(value, str) and value else None
    if name == 'Cargo.toml':
        return cargo_package_version(path.read_text(encoding='utf-8'))
    return None


def matching_template(recorded, manifest):
    for template in _VERSION_TEMPLATES:
        if recorded == template.format(version=manifest):
            return template
    return None


def refresh_version(name, entry, old_tree, new_tree):
    """Keep entry['version'] unless the manifest that explains it publishes a new one."""
    recorded = entry.get('version')
    if not isinstance(recorded, str) or not recorded:
        return None
    found = None
    for rel in version_candidates(old_tree):
        manifest = parsed_version(old_tree / rel)
        template = matching_template(recorded, manifest) if manifest else None
        if template:
            found = (rel, template)
            break
    if found is None:
        return f"WARNING: {name}: no manifest explains recorded version {recorded!r}; keeping it."
    rel, template = found
    path = new_tree / rel
    if not path.is_file():
        return f"WARNING: {name}: version manifest {rel} is gone; keeping {recorded!r}."
    manifest = parsed_version(path)
    if not manifest:
        return f"WARNING: {name}: version manifest {rel} has no version; keeping {recorded!r}."
    entry['version'] = template.format(version=manifest)
    return None


def license_files(tree):
    if not tree.is_dir():
        return []
    return [path for path in tree.rglob('*')
            if (path.is_file() or path.is_symlink()) and _LICENSE_NAME.match(path.name)]


_LICENSE_CHUNK = 65536


def digest_prefix(read):
    """Hash every byte the reader yields and keep at most one chunk of leading text."""
    digest = hashlib.sha256()
    prefix = bytearray()
    while True:
        chunk = read(_LICENSE_CHUNK)
        if not chunk:
            break
        digest.update(chunk)
        room = _LICENSE_CHUNK - len(prefix)
        if room > 0:
            prefix.extend(chunk[:room])
    return digest.hexdigest(), bytes(prefix)


def license_digest(path, root):
    """Full-file SHA-256 and a bounded prefix. An escaping symlink hashes its own text."""
    if path.is_symlink():
        link = os.readlink(path).encode()
        resolved = path.resolve()
        if not resolved.is_file() or not resolved.is_relative_to(root.resolve()):
            data = b'symlink:' + link
            return hashlib.sha256(data).hexdigest(), data
        path = resolved
    with path.open('rb') as handle:
        return digest_prefix(handle.read)


def license_token(prefix, digest):
    kind = classify_license(prefix.decode('utf-8', errors='replace'))
    return kind or 'unrecognized:' + digest


def classify_license(text):
    lowered = text.lower()
    if 'business source license 1.1' in lowered:
        return 'BUSL-1.1'
    if 'apache license' in lowered and 'version 2.0' in lowered:
        return 'Apache-2.0'
    if 'gnu general public license' in lowered and 'version 3' in lowered:
        return 'GPL-3.0'
    if 'gnu general public license' in lowered and 'version 2' in lowered:
        return 'GPL-2.0'
    if 'permission is hereby granted, free of charge' in lowered:
        return 'MIT'
    if 'permission to use, copy, modify, and/or distribute this software' in lowered:
        return 'ISC'
    if 'this is free and unencumbered software released into the public domain' in lowered:
        return 'Unlicense'
    if 'redistribution and use in source and binary forms' in lowered:
        if 'neither the name' in lowered:
            return 'BSD-3-Clause'
        return 'BSD-2-Clause'
    return None


def license_identities(tree):
    """Path, full-content hash, and SPDX id or an explicit unrecognized hash."""
    found = {}
    for path in license_files(tree):
        digest, prefix = license_digest(path, tree)
        found[path.relative_to(tree).as_posix()] = (digest, license_token(prefix, digest))
    return found


def recorded_license_ids(value):
    if not isinstance(value, str):
        return set()
    return set(_RECORDED_LICENSE.findall(value))


def license_changed(old_tree, new_tree, recorded):
    old_ids, new_ids = license_identities(old_tree), license_identities(new_tree)
    if old_ids != new_ids:
        return True
    recorded_ids = recorded_license_ids(recorded)
    recognized = {token for _digest, token in new_ids.values() if not str(token).startswith('unrecognized:')}
    return bool(recorded_ids) and not recorded_ids.issubset(recognized)


def canonical_license(tree):
    identities = license_identities(tree)
    if not identities:
        return None
    ranked = [rel for rel in identities if Path(rel).name.upper() in ('LICENSE', 'COPYING')]
    ranked.sort(key=lambda rel: (len(Path(rel).parts), rel))
    ordered = [identities[ranked[0]][1]] if ranked else []
    ordered.extend(sorted({token for _digest, token in identities.values()} - set(ordered)))
    return ordered[0] if len(ordered) == 1 else ' and '.join(ordered)


def file_records(tree):
    records = {}
    for path in tree.rglob('*'):
        if not path.is_file() and not path.is_symlink():
            continue
        rel = path.relative_to(tree).as_posix()
        if path.is_symlink():
            content = os.readlink(path).encode()
            mode = '120000'
        else:
            content = path.read_bytes()
            mode = '100755' if path.stat().st_mode & 0o111 else '100644'
        digest = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()
        records[rel] = {'git_blob': digest, 'mode': mode}
    return {key: records[key] for key in sorted(records)}


def stage_source(source, destination):
    shutil.copytree(source, destination, symlinks=True, copy_function=shutil.copy2)
    for path in source.rglob('*'):
        if path.is_symlink() or not path.is_file():
            continue
        (destination / path.relative_to(source)).chmod(path.stat().st_mode & 0o777)


def fail_at(label):
    if FAULT == label:
        raise OSError('injected fault: ' + label)


def write_bytes(path, data, fault=None):
    """Replace path atomically. A fault before replace leaves the previous bytes intact."""
    mode = path.stat().st_mode & 0o777 if path.is_file() and not path.is_symlink() else 0o644
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    os.close(descriptor)
    temporary = Path(name)
    try:
        temporary.write_bytes(data)
        temporary.chmod(mode)
        if fault:
            fail_at(fault)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_lock(path, lock):
    write_bytes(path, (json.dumps(lock, indent=2) + '\n').encode())


def assemble_vendor(vendor, staged_vendor, replacements):
    """Build the next vendor tree beside the live one. Unselected sources are copied."""
    replaced = {name for name, _staged in replacements}
    for child in vendor.iterdir():
        if child.name in replaced:
            continue
        dest = staged_vendor / child.name
        if child.is_symlink():
            os.symlink(os.readlink(child), dest)
        elif child.is_dir():
            shutil.copytree(child, dest, symlinks=True, copy_function=shutil.copy2)
        else:
            shutil.copy2(child, dest)
    for name, staged in replacements:
        os.rename(staged, staged_vendor / name)


def restore_vendor(vendor, backup, lock_path, original):
    """Put the previous lock and vendor back. No backup means vendor was not moved."""
    problems = []
    try:
        if lock_path.read_bytes() != original:
            write_bytes(lock_path, original, 'lock-restore')
    except OSError as error:
        problems.append(str(error))
    if problems:
        return problems
    try:
        if not backup.exists():
            return problems
        if vendor.is_symlink() or vendor.is_file():
            vendor.unlink()
        elif vendor.exists():
            shutil.rmtree(vendor)
        if vendor.exists():
            problems.append('vendor path still exists')
        else:
            os.rename(backup, vendor)
    except OSError as error:
        problems.append(str(error))
    return problems


def publish(root, lock, replacements):
    """Swap one staged vendor directory into place, then validate with verify_vendor."""
    install = install_module()
    lock_path = root / 'sources.lock.json'
    original = lock_path.read_bytes()
    vendor = root / 'vendor'
    work = Path(tempfile.mkdtemp(prefix='vendor-sync-backup-', dir=root))
    backup = work / 'previous'
    discard = False
    try:
        staged_vendor = work / 'vendor'
        staged_vendor.mkdir()
        assemble_vendor(vendor, staged_vendor, replacements)
        try:
            os.rename(vendor, backup)
            fail_at('rename-vendor')
            os.rename(staged_vendor, vendor)
            fail_at('rename-staged')
            write_lock(lock_path, lock)
            install.verify_vendor(root)
        except BaseException as error:
            problems = restore_vendor(vendor, backup, lock_path, original)
            if problems or backup.exists():
                raise ValueError(
                    f'vendor sync failed ({error}); restore incomplete: {"; ".join(problems)}; backups remain in {work}') from error
            raise
        discard = True
    finally:
        if discard or not backup.exists():
            shutil.rmtree(work, ignore_errors=True)


def drop_fresh_generation(root, generation):
    """Delete a sync-only checkout. Keep the installer's published current generation."""
    cache = root / '.tkstack/cache/upstreams'
    current = cache / 'current'
    try:
        if current.is_symlink() and current.resolve() == generation.resolve():
            return
        if generation.resolve().parent != cache.resolve() or not generation.name.startswith('generation-'):
            return
    except OSError:
        return
    shutil.rmtree(generation, ignore_errors=True)


def load_lock(root):
    lock = json.loads((root / 'sources.lock.json').read_text())
    if lock.get('version') != 1 or not isinstance(lock.get('sources'), dict):
        raise ValueError('Unsupported sources.lock.json version')
    return lock


def execute(root, args):
    if args.check and (args.dry_run or args.accept_license_change):
        raise ValueError('--check does not take --dry-run or --accept-license-change')
    if args.check:
        lock = load_lock(root)
        return check(lock, selected_names(lock, args.source or []))
    if args.dry_run:
        return sync_sources(root, args)
    with latest_module().update_lock(root):
        return sync_sources(root, args)


def sync_sources(root, args):
    lock = load_lock(root)
    requested = args.source or []
    accepted = set(args.accept_license_change or [])
    unknown = sorted(accepted - set(lock['sources']))
    if unknown:
        raise ValueError('Unknown source for --accept-license-change: ' + ', '.join(unknown))
    names = selected_names(lock, requested)
    generation = latest_module().prepare_sources(root, trust_cache=False)
    stage_root = None
    try:
        receipts = json.loads((generation / 'sources.json').read_text())
        updated = copy.deepcopy(lock)
        warnings = []
        blocked = []
        stage_root = Path(tempfile.mkdtemp(prefix='vendor-sync-', dir=root))
        staged = []
        for name in names:
            entry = updated['sources'][name]
            receipt = receipts.get(name)
            revision = receipt.get('revision') if isinstance(receipt, dict) else None
            if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{40}', revision):
                raise ValueError(f'{name}: upstream receipt is missing a revision')
            new_tree = generation / 'sources' / name
            old_tree = root / 'vendor' / name
            if not new_tree.is_dir():
                raise ValueError(f'{name}: upstream generation is missing')
            if not old_tree.is_dir():
                raise ValueError(f'{name}: vendor directory is missing')
            version_warning = refresh_version(name, entry, old_tree, new_tree)
            if version_warning:
                warnings.append(version_warning)
            if license_changed(old_tree, new_tree, entry.get('license')):
                proposed = canonical_license(new_tree) or 'none'
                if name in accepted:
                    entry['license'] = proposed
                else:
                    blocked.append((name, entry.get('license'), proposed))
            entry['revision'] = revision
            entry['files'] = file_records(new_tree)
            destination = stage_root / name
            stage_source(new_tree, destination)
            staged.append((name, destination))
        for line in warnings:
            print(line, file=sys.stderr)
        if blocked:
            for name, previous, proposed in blocked:
                print(f"WARNING: {name}: license identity changed from {previous!r} to {proposed!r}.", file=sys.stderr)
                print(f"WARNING: {name}: refusing to update vendor or sources.lock.json; pass --accept-license-change {name} to record it.",
                      file=sys.stderr)
            return 1
        if args.dry_run:
            for name, _destination in staged:
                print(f"dry-run {name} {lock['sources'][name].get('revision')} {updated['sources'][name]['revision']}")
            return 0
        publish(root, updated, staged)
        for name, _destination in staged:
            print(f"updated {name} {lock['sources'][name].get('revision')} {updated['sources'][name]['revision']}")
        return 0
    finally:
        if stage_root is not None:
            shutil.rmtree(stage_root, ignore_errors=True)
        drop_fresh_generation(root, generation)


def main(argv=None):
    try:
        return execute(tool_root(), parse_args(argv))
    except (OSError, ValueError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        print(f'vendor sync: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
