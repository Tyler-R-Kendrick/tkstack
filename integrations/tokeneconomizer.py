"""Install the current TokenEconomizer clone and register it with local harnesses.

The clone is the plugin marketplace. It stays at a stable path under the
checkout runtime and is updated with a fast-forward of the default branch.
The observed revision is recorded next to the other current-upstream receipts.
No version is pinned and nothing is copied into vendor/.

Registration is user-scope only. Defaults stay as upstream ships them
(tool pruning and the loop guard on, micro-skills off). No API key is read
or written.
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


REPOSITORY = 'https://github.com/microsoft/TokenEconomizer'
RECEIPT_NAME = 'tokeneconomizer'
PLUGIN = 'tokeneconomizer@tokeneconomizer'
REVISION = re.compile(r'[0-9a-f]{40}')
ALREADY = ('already installed', 'already exists', 'already added', 'already registered', 'already enabled')
MISSING = ('not found', 'not installed', 'no such', 'does not exist', "isn't installed", 'is not installed')

# Hosts TokenEconomizer can register. `commands` are presence probes.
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
    'cursor': {
        'commands': ('cursor-agent', 'cursor'), 'config': '.cursor',
        'install': (), 'update': (), 'remove': (),
    },
    'grok': {
        'commands': ('grok',), 'config': '.grok',
        'install': (('grok', 'plugin', 'marketplace', 'add', '{clone}'),
                    ('grok', 'plugin', 'install', 'tokeneconomizer', '--trust')),
        'update': (),
        'remove': (('grok', 'plugin', 'uninstall', 'tokeneconomizer'),
                   ('grok', 'plugin', 'marketplace', 'remove', 'tokeneconomizer')),
    },
    'opencode': {
        'commands': ('opencode',), 'config': '.config/opencode',
        'install': (), 'update': (), 'remove': (),
    },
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


def explain():
    print(KIMI)
    print(MUSE)
    print(T3)


def run(argv, home, tolerate=()):
    env = os.environ.copy()
    env['HOME'] = str(home)
    result = subprocess.run(argv, env=env, text=True, capture_output=True)
    if result.returncode == 0:
        return result
    detail = (result.stderr or result.stdout or '').strip()
    lowered = detail.lower()
    if tolerate and any(token in lowered for token in tolerate):
        return result
    raise ValueError(f'{shlex.join(argv)} failed: {detail[-800:]}')


def git(argv, home):
    result = run(argv, home)
    return result.stdout


def revision_of(text):
    token = text.split()[0] if text.split() else ''
    if not REVISION.fullmatch(token):
        raise ValueError(f'Unexpected TokenEconomizer revision: {text!r}')
    return token


def load_json(path):
    if not path.is_file():
        return {}
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError(f'Invalid TokenEconomizer receipt: {path}')
    return data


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
    if not REPOSITORY.startswith('https://github.com/microsoft/TokenEconomizer'):
        raise ValueError(f'Unexpected TokenEconomizer repository: {REPOSITORY}')
    if '@' in REPOSITORY or REVISION.search(REPOSITORY):
        raise ValueError('TokenEconomizer must track the default branch, not a pinned revision')


def prepare(root, home):
    """Clone or fast-forward the default branch and record the revision."""
    validate_repository()
    destination = clone_path(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    receipt = read_receipt(root)
    if (destination / '.git').is_dir():
        local = revision_of(git(['git', '-C', str(destination), 'rev-parse', 'HEAD'], home))
        remote = revision_of(git(['git', 'ls-remote', REPOSITORY + '.git', 'HEAD'], home))
        if (receipt and receipt.get('repository') == REPOSITORY and receipt.get('revision') == local == remote):
            return destination, local, False
        git(['git', '-C', str(destination), 'pull', '--ff-only', '--quiet'], home)
        local = revision_of(git(['git', '-C', str(destination), 'rev-parse', 'HEAD'], home))
        changed = True
    else:
        if destination.exists():
            raise ValueError(f'Refusing to replace TokenEconomizer path: {destination}')
        try:
            git(['git', 'clone', '--quiet', '--depth', '1', REPOSITORY + '.git', str(destination)], home)
        except Exception:
            if destination.exists() and not (destination / '.git').is_dir():
                shutil.rmtree(destination, ignore_errors=True)
            raise
        local = revision_of(git(['git', '-C', str(destination), 'rev-parse', 'HEAD'], home))
        changed = True
    write_receipt(root, local)
    return destination, local, changed


def on_path(names):
    for name in names:
        if shutil.which(name):
            return name
    return None


def considered(home):
    """Yield (name, spec, available command or None, config exists)."""
    for name, spec in HOSTS.items():
        yield name, spec, on_path(spec['commands']), home.joinpath(spec['config']).exists()


def skipped(name, command, config_exists):
    present = bool(command or config_exists)
    if name == 'cursor' and present and platform.system().lower() == 'windows':
        say('skipping cursor; Cursor support is macOS and Linux only.')
        return True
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


def only_ours(path):
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return False
    plugins = data.get('plugins') if isinstance(data, dict) else None
    return (isinstance(data, dict) and data.get('name') == 'tokeneconomizer' and isinstance(plugins, list)
            and bool(plugins) and all(isinstance(item, dict) and item.get('name') == 'tokeneconomizer' for item in plugins))


def inside(home, path):
    resolved = path.resolve()
    if not resolved.is_relative_to(home.resolve()):
        raise ValueError(f'TokenEconomizer path escapes the home directory: {path}')
    return resolved


def backup_cursor_market(home):
    market = cursor_market(home)
    backup = cursor_backup(home)
    if market.is_file() and not backup.is_file() and not only_ours(market):
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(market.read_bytes())


def build_cursor(home, clone):
    script = clone / 'scripts/build_plugin.py'
    if not script.is_file():
        raise ValueError(f'TokenEconomizer clone is missing {script}')
    backup_cursor_market(home)
    argv = (sys.executable, str(script), '--out', str(cursor_out(home)))
    announce(argv)
    run(argv, home)


def link_opencode(home, clone):
    source = opencode_source(clone)
    if not source.is_file():
        raise ValueError(f'TokenEconomizer clone is missing {source}')
    link = opencode_link(home)
    if link.is_symlink() and link.resolve() == source.resolve():
        return True
    if link.exists() or link.is_symlink():
        say('preserving the existing opencode plugin path; not replacing it.')
        return False
    link.parent.mkdir(parents=True, exist_ok=True)
    say(f'link {source} -> {link}')
    link.symlink_to(source)
    return True


def launcher(home, clone):
    script = clone / 'plugin/scripts/te'
    if not script.is_file():
        raise ValueError(f'TokenEconomizer clone is missing {script}')
    state = home / '.tokeneconomizer'
    state.mkdir(parents=True, exist_ok=True)
    os.chmod(state, 0o700)
    path = state / 'bin/te'
    path.parent.mkdir(parents=True, exist_ok=True)
    body = '#!/bin/sh\nexec ' + shlex.quote(str(script)) + ' "$@"\n'
    if not path.is_file() or path.read_text() != body:
        path.write_text(body)
        path.chmod(0o700)
    return path


def verify(home, clone, name):
    path = launcher(home, clone)
    argv = (str(path), '--host', name, 'status')
    announce(argv)
    run(argv, home)


def register_host(home, clone, name, spec, changed, owned):
    if name == 'cursor':
        if changed or 'cursor' not in owned:
            build_cursor(home, clone)
        owned['cursor'] = {'directory': str(cursor_plugin(home))}
    elif name == 'opencode':
        if not link_opencode(home, clone):
            return
        owned['opencode'] = {'symlink': str(opencode_link(home))}
    else:
        action = 'update' if name in owned and changed else 'install'
        if name not in owned or (changed and spec[action]):
            for argv in spec['install' if name not in owned else action]:
                rendered = render(argv, clone)
                announce(rendered)
                run(rendered, home, ALREADY)
        owned[name] = {'plugin': 'tokeneconomizer' if name == 'grok' else PLUGIN}
    verify(home, clone, name)


def write_registration(home, clone, revision, owned):
    write_json(registration_path(home), {
        'clone': str(clone), 'hosts': owned, 'repository': REPOSITORY, 'revision': revision})


def install(root, home):
    clone, revision, changed = prepare(root, home)
    previous = load_json(registration_path(home))
    owned = dict(previous.get('hosts') or {})
    if previous.get('revision') != revision:
        changed = True
    explain()
    say(f'revision {revision}')
    for name, spec, command, config_exists in considered(home):
        if skipped(name, command, config_exists):
            continue
        register_host(home, clone, name, spec, changed or name not in owned, owned)
    write_registration(home, clone, revision, owned)


def preview(root, home):
    destination = clone_path(root)
    explain()
    if (destination / '.git').is_dir():
        say(f'would fast-forward {destination}')
    else:
        say(f'would clone {REPOSITORY} into {destination}')
    for name, spec, command, config_exists in considered(home):
        if skipped(name, command, config_exists):
            continue
        clone = destination
        if name == 'cursor':
            announce((sys.executable, str(clone / 'scripts/build_plugin.py'), '--out', str(cursor_out(home))))
        elif name == 'opencode':
            say(f'would link {opencode_source(clone)} -> {opencode_link(home)}')
        else:
            for argv in spec['install']:
                announce(render(argv, clone))
        say(f'would run {home / ".tokeneconomizer/bin/te"} --host {name} status')


def report(root):
    receipt = read_receipt(root)
    explain()
    if receipt and receipt.get('revision'):
        say(f'revision {receipt["revision"]}')
    else:
        say('not installed; an online home setup clones the current default branch.')


def restore_cursor_market(home):
    market = cursor_market(home)
    backup = cursor_backup(home)
    if backup.is_file():
        market.parent.mkdir(parents=True, exist_ok=True)
        market.write_bytes(backup.read_bytes())
        backup.unlink()
    elif market.is_file() and only_ours(market):
        market.unlink()


def remove_cursor(home):
    plugin = cursor_plugin(home)
    if plugin.is_symlink():
        plugin.unlink()
    elif plugin.exists():
        inside(home, plugin)
        shutil.rmtree(plugin)
    restore_cursor_market(home)


def remove_opencode(home, clone):
    link = opencode_link(home)
    source = opencode_source(clone) if clone else None
    if not link.is_symlink():
        return
    if source is not None and link.resolve() == source.resolve():
        link.unlink()


def remove(root, home):
    record = load_json(registration_path(home))
    hosts = record.get('hosts') if isinstance(record.get('hosts'), dict) else {}
    clone = Path(record['clone']) if isinstance(record.get('clone'), str) else clone_path(root)
    explain()
    if not hosts:
        say('nothing registered.')
        return
    for name, spec in HOSTS.items():
        if name not in hosts:
            continue
        if spec['remove']:
            if on_path(spec['commands']):
                for argv in spec['remove']:
                    rendered = render(argv, clone)
                    announce(rendered)
                    run(rendered, home, (*ALREADY, *MISSING))
            else:
                say(f'skipping {name} removal; {spec["commands"][0]} is not on PATH.')
        if name == 'cursor':
            remove_cursor(home)
        elif name == 'opencode':
            remove_opencode(home, clone)
    registration = registration_path(home)
    if registration.is_file():
        registration.unlink()
    say('removed registered host plugins. The clone and learned ~/.tokeneconomizer state were left in place.')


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


def receipt_digest(root):
    """Stable identity of the recorded revision, for tests and diagnostics."""
    receipt = read_receipt(root) or {}
    raw = json.dumps(receipt, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()
