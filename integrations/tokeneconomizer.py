"""Install the current TokenEconomizer clone and register it with local harnesses.

The clone stays under the checkout runtime and fast-forwards the default branch.
The observed revision is recorded next to the other current-upstream receipts.
No version is pinned and nothing is copied into vendor/. Registration is
user-scope only. Defaults stay as upstream ships them. No API key is read
or written. The build script and host commands see a scrubbed environment.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile


REPOSITORY = 'https://github.com/microsoft/TokenEconomizer'
RECEIPT_NAME = 'tokeneconomizer'
PLUGIN = 'tokeneconomizer@tokeneconomizer'
REVISION = re.compile(r'[0-9a-f]{40}')
NETWORK_TIMEOUT = 120
ALREADY = ('already installed', 'already exists', 'already added', 'already registered', 'already enabled')
MISSING = ('not found', 'not installed', 'no such', 'does not exist', "isn't installed", 'is not installed')
_KEEP = ('PATH', 'LANG', 'TMPDIR')
_SECRET = ('SECRET', 'TOKEN', 'PASSWORD', 'PASSWD', 'CREDENTIAL', 'API_KEY', 'APIKEY', 'PRIVATE', 'SESSION', 'COOKIE', 'AUTH')
WINDOWS = ('skipping host registration on Windows; Cursor support is macOS and Linux only, '
           'and the te launcher and plugin symlinks are POSIX-only.')
_OWNED = '.tkstack-owned'

# `install` / `update` / `remove` are argv templates; `{clone}` is the absolute clone.
HOSTS = {
    'claude': {
        'commands': ('claude',), 'config': '.claude',
        'install': (('claude', 'plugin', 'marketplace', 'add', '{clone}'),
                    ('claude', 'plugin', 'install', PLUGIN)),
        'update': (),
        'remove': (('claude', 'plugin', 'uninstall', PLUGIN),
                   ('claude', 'plugin', 'marketplace', 'remove', 'tokeneconomizer')),
    },
    'codex': {
        'commands': ('codex',), 'config': '.codex',
        'install': (('codex', 'plugin', 'marketplace', 'add', '{clone}'),
                    ('codex', 'plugin', 'add', PLUGIN)),
        'update': (('codex', 'plugin', 'add', PLUGIN),),
        'remove': (('codex', 'plugin', 'remove', PLUGIN),
                   ('codex', 'plugin', 'marketplace', 'remove', 'tokeneconomizer')),
    },
    'copilot': {
        'commands': ('copilot',), 'config': '.copilot',
        'install': (('copilot', 'plugin', 'marketplace', 'add', '{clone}'),
                    ('copilot', 'plugin', 'install', PLUGIN)),
        'update': (),
        'remove': (('copilot', 'plugin', 'uninstall', PLUGIN),
                   ('copilot', 'plugin', 'marketplace', 'remove', 'tokeneconomizer')),
    },
    'cursor': {'commands': ('cursor-agent', 'cursor'), 'config': '.cursor', 'install': (), 'update': (), 'remove': ()},
    'grok': {
        'commands': ('grok',), 'config': '.grok',
        'install': (('grok', 'plugin', 'marketplace', 'add', '{clone}'),
                    ('grok', 'plugin', 'install', 'tokeneconomizer', '--trust')),
        'update': (),
        'remove': (('grok', 'plugin', 'uninstall', 'tokeneconomizer'),
                   ('grok', 'plugin', 'marketplace', 'remove', 'tokeneconomizer')),
    },
    'opencode': {'commands': ('opencode',), 'config': '.config/opencode', 'install': (), 'update': (), 'remove': ()},
}
CLI_REQUIRED = {'claude', 'codex', 'copilot', 'grok'}
KIMI = 'TokenEconomizer: Kimi Code is not supported; TokenEconomizer has no install route for it.'
MUSE = 'TokenEconomizer: Muse Code is not supported; TokenEconomizer has no install route for it.'
T3 = ('TokenEconomizer: T3 Code inherits it from the harness it launches '
      '(Claude Code, Codex, Grok, or opencode); T3 Code has no separate install.')


def integration_dir(root):
    return root / '.tkstack/runtime/integrations'


def clone_path(root):
    return integration_dir(root) / 'tokeneconomizer'


def receipt_path(root):
    return integration_dir(root) / 'sources.json'


def registration_path(home):
    return home / '.tkstack/tokeneconomizer.json'


def cursor_out(home):
    return home / '.cursor/plugins/local'


def cursor_plugin(home):
    return cursor_out(home) / 'tokeneconomizer'


def cursor_market(home):
    return cursor_out(home) / '.claude-plugin/marketplace.json'


def cursor_backup(home):
    return home / '.tkstack/tokeneconomizer-cursor-marketplace.json'


def opencode_link(home):
    return home / '.config/opencode/plugins/tokeneconomizer.ts'


def opencode_source(clone):
    return clone / 'plugin/opencode/tokeneconomizer.ts'


def say(*parts):
    print('TokenEconomizer:', *parts)


_EXPECTED = (ValueError, TimeoutError, OSError)


def flat(error):
    return ' '.join(str(error).split())


def host_failed(name, error):
    say(f'{name} failed: {flat(error)}; continuing.')


def skip_clone(error):
    say(f'skipping TokenEconomizer; {flat(error)}.')


def explain():
    print(KIMI)
    print(MUSE)
    print(T3)


def windows():
    return platform.system().lower() == 'windows'


def child_env(home):
    """PATH, HOME, LANG, and TMPDIR only, and nothing whose name looks secret."""
    env = {'HOME': str(home)}
    for key in _KEEP:
        value = os.environ.get(key)
        if value and not any(part in key.upper() for part in _SECRET):
            env[key] = value
    return env


def run(argv, home, cwd, tolerate=(), scrub=False, timeout=60):
    env = child_env(home) if scrub else os.environ.copy()
    env['HOME'] = str(home)
    try:
        result = subprocess.run(list(argv), cwd=cwd, env=env, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise TimeoutError(f'{shlex.join(argv)} timed out after {timeout}s') from error
    text = ((result.stderr or '') + '\n' + (result.stdout or '')).lower()
    if result.returncode and not (tolerate and any(token in text for token in tolerate)):
        detail = (result.stderr or result.stdout or '').strip()
        raise ValueError(f'{shlex.join(argv)} failed: {detail[-800:]}')
    return result


def added(result):
    text = ((result.stdout or '') + '\n' + (result.stderr or '')).lower()
    return result.returncode == 0 and not any(token in text for token in ALREADY)


def git(argv, home, cwd, network=False):
    return run(argv, home, cwd, timeout=NETWORK_TIMEOUT if network else 60).stdout


def revision_of(text):
    token = text.split()[0] if text.split() else ''
    if not REVISION.fullmatch(token):
        raise ValueError(f'Unexpected TokenEconomizer revision: {text!r}')
    return token


def load_json(path):
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        if path not in load_json.seen:
            load_json.seen.add(path)
            say(f'ignoring malformed JSON in {path.name}.')
        return {}
    if not isinstance(data, dict):
        raise ValueError(f'Invalid TokenEconomizer receipt: {path}')
    return data


load_json.seen = set()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def read_receipt(root):
    entry = load_json(receipt_path(root)).get(RECEIPT_NAME)
    return entry if isinstance(entry, dict) else None


def write_receipt(root, revision):
    path = receipt_path(root)
    data = load_json(path)
    data[RECEIPT_NAME] = {'repository': REPOSITORY, 'revision': revision}
    write_json(path, data)


def validate_repository():
    if re.fullmatch(r'https://github.com/microsoft/TokenEconomizer', REPOSITORY) is None:
        raise ValueError(f'Unexpected TokenEconomizer repository: {REPOSITORY}')


def local_revision(destination, home, cwd):
    return revision_of(git(['git', '-C', str(destination), 'rev-parse', 'HEAD'], home, cwd))


def reclone(destination, home, cwd):
    """Replace a partial clone by cloning into a temp directory, then moving it."""
    staging = Path(tempfile.mkdtemp(prefix='te-', dir=destination.parent))
    try:
        cloned = staging / 'clone'
        git(['git', 'clone', '--quiet', '--depth', '1', REPOSITORY + '.git', str(cloned)], home, cwd, network=True)
        aside = destination.with_name(destination.name + '.old')
        if aside.exists():
            shutil.rmtree(aside)
        destination.rename(aside)
        try:
            cloned.rename(destination)
        except Exception:
            if not destination.exists():
                aside.rename(destination)
            raise
        shutil.rmtree(aside, ignore_errors=True)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def obtain(destination, home, cwd):
    """Return (revision, changed). None means no usable clone was obtained."""
    if (destination / '.git').is_dir():
        try:
            local = local_revision(destination, home, cwd)
            # A readable HEAD with no origin is incomplete, not a foreign checkout.
            if not trusted_origin(destination, home, cwd):
                raise ValueError('incomplete TokenEconomizer clone')
            return local, False
        except _EXPECTED:
            say('replacing an incomplete TokenEconomizer clone.')
            try:
                reclone(destination, home, cwd)
                return local_revision(destination, home, cwd), True
            except _EXPECTED as error:
                skip_clone(error)
                return None
    if destination.exists():
        skip_clone(f'refusing to replace {destination}')
        return None
    try:
        git(['git', 'clone', '--quiet', '--depth', '1', REPOSITORY + '.git', str(destination)], home, cwd, network=True)
        return local_revision(destination, home, cwd), True
    except _EXPECTED as error:
        if destination.exists() and not (destination / '.git').is_dir():
            shutil.rmtree(destination, ignore_errors=True)
        skip_clone(error)
        return None


def origin_url(destination, home, cwd):
    """Return the origin URL, or '' when the checkout has no usable origin."""
    try:
        return git(['git', '-C', str(destination), 'remote', 'get-url', 'origin'], home, cwd).strip().rstrip('/')
    except _EXPECTED:
        return ''


def trusted_origin(destination, home, cwd):
    return origin_url(destination, home, cwd) in (REPOSITORY, REPOSITORY + '.git')


def keep_local(root, destination, local, changed, error, home, cwd):
    """Keep a Microsoft clone when the network update cannot finish."""
    if not trusted_origin(destination, home, cwd):
        skip_clone('the existing clone origin is not microsoft/TokenEconomizer')
        return None
    say(f'using the existing TokenEconomizer clone; network update failed: {flat(error)}.')
    write_receipt(root, local)
    return destination, local, changed


def prepare(root, home, cwd):
    """Clone or fast-forward the default branch and record the revision.

    Returns None when the clone cannot be obtained or its origin is not the
    hardcoded Microsoft URL, so home setup continues. A Microsoft clone already
    on disk is kept when the network update fails. The receipt is written only
    when local HEAD matches that URL's HEAD.
    """
    validate_repository()
    destination = clone_path(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if (destination / '.git').is_dir():
        url = origin_url(destination, home, cwd)
        # Missing origin falls through so obtain can reclone. A different URL does not.
        if url and url not in (REPOSITORY, REPOSITORY + '.git'):
            skip_clone('the existing clone origin is not microsoft/TokenEconomizer')
            return None
    got = obtain(destination, home, cwd)
    if got is None:
        return None
    local, changed = got
    try:
        remote = revision_of(git(['git', 'ls-remote', REPOSITORY + '.git', 'HEAD'], home, cwd, network=True))
    except _EXPECTED as error:
        return keep_local(root, destination, local, changed, error, home, cwd)
    receipt = read_receipt(root)
    if not changed and receipt and receipt.get('repository') == REPOSITORY and receipt.get('revision') == local == remote:
        return destination, local, False
    if local != remote:
        try:
            git(['git', '-C', str(destination), 'fetch', '--quiet', REPOSITORY + '.git', 'HEAD'], home, cwd, network=True)
            git(['git', '-C', str(destination), 'merge', '--ff-only', '--quiet', 'FETCH_HEAD'], home, cwd)
            local = local_revision(destination, home, cwd)
            changed = True
        except _EXPECTED as error:
            if 'fast-forward' in flat(error).lower():
                say('skipping TokenEconomizer; cannot fast-forward to microsoft/TokenEconomizer HEAD.')
                return None
            return keep_local(root, destination, local, changed, error, home, cwd)
    if local != remote:
        say('skipping TokenEconomizer; local HEAD does not match microsoft/TokenEconomizer.')
        return None
    write_receipt(root, local)
    return destination, local, changed


def on_path(names):
    for name in names:
        if shutil.which(name):
            return name
    return None


def considered(home):
    for name, spec in HOSTS.items():
        yield name, spec, on_path(spec['commands']), home.joinpath(spec['config']).exists()


def skipped(name, command, config_exists):
    if command or (config_exists and name not in CLI_REQUIRED):
        return False
    if config_exists:
        say(f'skipping {name}; {HOSTS[name]["config"]} exists but {HOSTS[name]["commands"][0]} is not on PATH.')
    else:
        say(f'skipping {name}; not installed.')
    return True


def render(argv, clone):
    return tuple(part.replace('{clone}', str(clone)) for part in argv)


def announce(argv):
    say(shlex.join(argv))


def inside(home, path):
    resolved = path.resolve()
    if not resolved.is_relative_to(home.resolve()):
        raise ValueError(f'TokenEconomizer path escapes the home directory: {path}')
    return resolved


def produced_sha(record):
    value = record.get('cursor_market_sha256') if isinstance(record, dict) else None
    return value if isinstance(value, str) else ''


def backup_cursor_market(home, produced):
    """Copy a pre-existing marketplace once. Never replace that backup."""
    market, backup = cursor_market(home), cursor_backup(home)
    if backup.exists() or backup.is_symlink() or not market.is_file() or digest(market) == produced:
        return
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_bytes(market.read_bytes())


def build_cursor(home, clone, cwd, owned_before, produced):
    plugin = cursor_plugin(home)
    # Receipt ownership is stale once the user replaces the directory or swaps in a symlink.
    replaced = plugin.is_symlink() or not (plugin / _OWNED).is_file()
    if (plugin.exists() or plugin.is_symlink()) and ('cursor' not in owned_before or replaced):
        say('preserving the existing Cursor plugin; not replacing it.')
        return ''
    script = clone / 'scripts/build_plugin.py'
    if not script.is_file():
        raise ValueError(f'TokenEconomizer clone is missing {script}')
    market = cursor_market(home)
    prior = market.read_bytes() if market.is_file() else None
    backup_cursor_market(home, produced)
    argv = (sys.executable, str(script), '--out', str(cursor_out(home)))
    announce(argv)
    try:
        run(argv, home, cwd, scrub=True)
    except _EXPECTED:
        if prior is None:
            market.unlink(missing_ok=True)
        else:
            market.parent.mkdir(parents=True, exist_ok=True)
            market.write_bytes(prior)
        raise
    if not market.is_file():
        raise ValueError(f'TokenEconomizer Cursor build did not write {market}')
    (plugin / _OWNED).write_text('1\n')
    return digest(market)


def same_target(link, source):
    try:
        return link.is_symlink() and link.resolve() == source.resolve()
    except OSError:
        return False


def link_opencode(home, clone, owned_before):
    source = opencode_source(clone)
    if not source.is_file():
        raise ValueError(f'TokenEconomizer clone is missing {source}')
    link = opencode_link(home)
    if same_target(link, source) and 'opencode' in owned_before:
        return True
    if link.exists() or link.is_symlink():
        say('preserving the existing opencode plugin path; not replacing it.')
        return False
    if windows():
        return False
    link.parent.mkdir(parents=True, exist_ok=True)
    say(f'link {source} -> {link}')
    link.symlink_to(source)
    return True


def verify(home, clone, cwd, name):
    script = clone / 'plugin/scripts/te'
    if not script.is_file():
        raise ValueError(f'TokenEconomizer clone is missing {script}')
    argv = (str(script), '--host', name, 'status')
    announce(argv)
    run(argv, home, cwd, scrub=True)


def bind_cli(home, clone, cwd, name, spec, changed, owned):
    previous = owned.get(name) if isinstance(owned.get(name), dict) else {}
    record = {key: True for key in ('marketplace', 'plugin') if previous.get(key) is True}
    steps = []
    if not record.get('marketplace'):
        steps.append(('marketplace', spec['install'][0]))
    if not record.get('plugin'):
        steps.append(('plugin', spec['install'][1]))
    elif changed and spec['update']:
        steps.append(('plugin', spec['update'][0]))
    for key, argv in steps:
        rendered = render(argv, clone)
        announce(rendered)
        result = run(rendered, home, cwd, ALREADY, scrub=True)
        if record.get(key) or added(result):
            record[key] = True
            owned[name] = record
    if not record:
        owned.pop(name, None)


def register_host(home, clone, cwd, name, spec, changed, owned, owned_before, produced):
    found = ''
    if name == 'cursor':
        if changed or 'cursor' not in owned_before:
            found = build_cursor(home, clone, cwd, owned_before, produced)
            if found:
                owned['cursor'] = {'directory': str(cursor_plugin(home))}
            else:
                owned.pop('cursor', None)
    elif name == 'opencode':
        if link_opencode(home, clone, owned_before):
            owned['opencode'] = {'symlink': str(opencode_link(home))}
        else:
            owned.pop('opencode', None)
    else:
        bind_cli(home, clone, cwd, name, spec, changed, owned)
    verify(home, clone, cwd, name)
    return found


def write_registration(home, clone, revision, owned, produced):
    data = {'clone': str(clone), 'hosts': owned, 'repository': REPOSITORY, 'revision': revision}
    if produced:
        data['cursor_market_sha256'] = produced
    write_json(registration_path(home), data)


def install(root, home):
    with tempfile.TemporaryDirectory(prefix='tokeneconomizer-') as raw:
        cwd = Path(raw)
        prepared = prepare(root, home, cwd)
        if prepared is None:
            return
        clone, revision, changed = prepared
        previous = load_json(registration_path(home))
        owned = dict(previous.get('hosts') or {})
        owned_before = dict(owned)
        produced = produced_sha(previous)
        if previous.get('revision') != revision:
            changed = True
        explain()
        say(f'revision {revision}')
        if windows():
            say(WINDOWS)
        else:
            for name, spec, command, config_exists in considered(home):
                if skipped(name, command, config_exists):
                    continue
                try:
                    found = register_host(
                        home, clone, cwd, name, spec, changed or name not in owned_before, owned, owned_before, produced)
                except _EXPECTED as error:
                    host_failed(name, error)
                    continue
                if found:
                    produced = found
        if produced and not cursor_market(home).is_file():
            produced = ''
        write_registration(home, clone, revision, owned, produced)


def preview(root, home):
    destination = clone_path(root)
    explain()
    say(f'would fast-forward {destination}' if (destination / '.git').is_dir() else f'would clone {REPOSITORY} into {destination}')
    if windows():
        say(WINDOWS)
        return
    for name, spec, command, config_exists in considered(home):
        if skipped(name, command, config_exists):
            continue
        if name == 'cursor':
            announce((sys.executable, str(destination / 'scripts/build_plugin.py'), '--out', str(cursor_out(home))))
        elif name == 'opencode':
            say(f'would link {opencode_source(destination)} -> {opencode_link(home)}')
        else:
            for argv in spec['install']:
                announce(render(argv, destination))
        say(f'would run {destination / "plugin/scripts/te"} --host {name} status')


def report(root):
    receipt = read_receipt(root)
    explain()
    say(f'revision {receipt["revision"]}' if receipt and receipt.get('revision')
        else 'not installed; an online home setup clones the current default branch.')


def restore_market(home, produced):
    """Restore our marketplace, or keep a file the user changed after install."""
    market, backup = cursor_market(home), cursor_backup(home)
    current = digest(market) if market.is_file() else ''
    if produced and current and current != produced:
        say('preserving the Cursor marketplace; it changed after install.')
        return 'preserved'
    if backup.is_file():
        market.parent.mkdir(parents=True, exist_ok=True)
        market.write_bytes(backup.read_bytes())
        backup.unlink()
        return 'restored'
    if produced and current == produced:
        market.unlink()
        return 'removed'
    return 'noop'


def remove_cursor(home):
    plugin = cursor_plugin(home)
    if not plugin.exists() and not plugin.is_symlink():
        return
    if plugin.is_symlink() or not (plugin / _OWNED).is_file():
        say('preserving the existing Cursor plugin; not replacing it.')
        return
    inside(home, plugin)
    shutil.rmtree(plugin)


def remove_opencode(home, clone):
    link = opencode_link(home)
    if link.is_symlink() and same_target(link, opencode_source(clone)):
        link.unlink()


def unbind_cli(home, cwd, name, spec, info):
    if not on_path(spec['commands']):
        say(f'keeping {name} registered; {spec["commands"][0]} is not on PATH.')
        return False
    for key, argv in (('plugin', spec['remove'][0]), ('marketplace', spec['remove'][1])):
        if info.get(key) is not True:
            continue
        rendered = render(argv, '')
        announce(rendered)
        run(rendered, home, cwd, (*ALREADY, *MISSING), scrub=True)
    return True


def remove(root, home):
    record = load_json(registration_path(home))
    hosts = record.get('hosts') if isinstance(record.get('hosts'), dict) else {}
    produced = produced_sha(record)
    clone = Path(record['clone']) if isinstance(record.get('clone'), str) else clone_path(root)
    explain()
    if not hosts and not cursor_backup(home).is_file() and not produced:
        say('nothing registered.')
        return
    kept, state = {}, 'noop'
    with tempfile.TemporaryDirectory(prefix='tokeneconomizer-') as raw:
        cwd = Path(raw)
        for name, spec in HOSTS.items():
            if name not in hosts:
                continue
            info = hosts[name] if isinstance(hosts[name], dict) else {}
            try:
                if spec['remove'] and not unbind_cli(home, cwd, name, spec, info):
                    kept[name] = info
                    continue
                if name == 'cursor':
                    remove_cursor(home)
                elif name == 'opencode':
                    remove_opencode(home, clone)
            except _EXPECTED as error:
                host_failed(name, error)
                kept[name] = info
        if 'cursor' not in kept and (cursor_backup(home).is_file() or produced or 'cursor' in hosts):
            try:
                state = restore_market(home, produced)
            except _EXPECTED as error:
                host_failed('cursor', error)
    path = registration_path(home)
    if hosts and kept:
        record['hosts'] = kept
        if 'cursor' not in kept and state != 'preserved':
            record.pop('cursor_market_sha256', None)
        write_json(path, record)
    elif state == 'preserved' and produced:
        write_json(path, {'cursor_market_sha256': produced})
    elif path.is_file():
        path.unlink()
    if not hosts:
        say('nothing registered.')
        return
    tail = 'The clone and learned ~/.tokeneconomizer state were left in place.'
    names = ', '.join(sorted(kept))
    if not kept:
        say('removed registered host plugins.', tail)
    elif len(kept) == len(hosts):
        say(f'kept {names}.', tail)
    else:
        say(f'kept {names}; removed the other registered host plugins.', tail)


def sync(root, home, args):
    """Home-scope entry point used by the dotfiles installer."""
    if args.dry_run:
        preview(root, home)
    elif args.check or args.status:
        report(root)
    elif args.uninstall:
        remove(root, home)
    elif os.environ.get('TKSTACK_OFFLINE') == '1':
        explain()
        say('offline; skipped until an online home setup.')
    else:
        install(root, home)
