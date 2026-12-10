#!/usr/bin/env python3
"""Advance direct pins and recompile hash locks with --upgrade so transitive pins move."""
import json
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

LOCKS = (
    "skills/constrain/requirements/requirements.lock",
    "skills/learn/skills/codify/requirements/requirements.lock",
    "skills/learn/skills/skillify/scripts/codify_runtime/requirements/requirements.lock",
    "skills/learn/skills/flowify/templates/maf/requirements.lock",
    "skills/learn/skills/reusify/examples/copier/requirements.lock",
)
VALUE_FLAGS = {
    "-c", "--constraint", "--override", "--python", "--python-version", "--python-platform",
    "--cache-dir", "--index-url", "--extra-index-url", "--upgrade-package", "--annotation-style",
    "--custom-compile-command", "--prefix", "--exclude-newer", "--emit-index-url",
}
PIN = re.compile(r"^(\s*)([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]+\])?==([^;\s#]+)(.*)$")
RESOLVED = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\\\s]+)")


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def rel(path, root):
    return path.resolve().relative_to(root).as_posix()


def header_argv(text):
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") and "uv pip compile" in stripped:
            argv = shlex.split(stripped.lstrip("#").strip())
            if argv[:3] == ["uv", "pip", "compile"]:
                return argv
    raise SystemExit("missing uv pip compile header")


def cwd_for(root, lock, argv):
    if any("/" in token and (root / token).exists() for token in argv):
        return root
    return lock.parent


def resolve(cwd, token):
    path = Path(token)
    return path.resolve() if path.is_absolute() else (cwd / path).resolve()


def split_compile(argv):
    inputs, output, index = [], None, 3
    while index < len(argv):
        token = argv[index]
        if token in ("-o", "--output-file"):
            output = argv[index + 1]
            index += 2
            continue
        if token in VALUE_FLAGS:
            index += 2
            continue
        if token.startswith("-"):
            index += 1
            continue
        inputs.append(token)
        index += 1
    return inputs, output


def upgrade_argv(argv, token, temp_in, temp_out):
    rebuilt, index = [], 0
    while index < len(argv):
        item = argv[index]
        if item in ("-o", "--output-file"):
            rebuilt.extend((item, temp_out))
            index += 2
            continue
        rebuilt.append(temp_in if item == token else item)
        index += 1
    if "--upgrade" not in rebuilt:
        rebuilt[3:3] = ["--upgrade"]
    return rebuilt


def ensure_hashes(argv):
    rebuilt = list(argv)
    if "--generate-hashes" not in rebuilt:
        rebuilt[3:3] = ["--generate-hashes"]
    if "--upgrade" not in rebuilt:
        rebuilt[3:3] = ["--upgrade"]
    return rebuilt


def versions(text):
    found = {}
    for line in text.splitlines():
        match = RESOLVED.match(line.strip())
        if match:
            found[norm(match.group(1))] = match.group(2)
    return found


def relax(text):
    lines = []
    for line in text.splitlines(keepends=True):
        raw = line[:-1] if line.endswith("\n") else line
        newline = "\n" if line.endswith("\n") else ""
        match = PIN.match(raw)
        if match:
            lines.append(f"{match.group(1)}{match.group(2)}{match.group(3) or ''}{match.group(5)}{newline}")
        else:
            lines.append(line)
    return "".join(lines)


def apply_pins(text, found):
    lines, changes = [], []
    for line in text.splitlines(keepends=True):
        raw = line[:-1] if line.endswith("\n") else line
        newline = "\n" if line.endswith("\n") else ""
        match = PIN.match(raw)
        if not match:
            lines.append(line)
            continue
        key = norm(match.group(2))
        if key not in found:
            raise SystemExit("unresolved direct pin: " + match.group(2))
        updated = found[key]
        if updated == match.group(4):
            lines.append(line)
            continue
        changes.append((match.group(2), match.group(4), updated))
        extra = match.group(3) or ""
        lines.append(f"{match.group(1)}{match.group(2)}{extra}=={updated}{match.group(5)}{newline}")
    return "".join(lines), changes


def default_run(argv, cwd):
    subprocess.run(argv, cwd=cwd, check=True)


def snapshots(root):
    found = {}
    for workflow in root.glob("skills/**/scripts/workflow.lock.json"):
        data = json.loads(workflow.read_text(encoding="utf-8"))
        files = data.get("files")
        if not isinstance(files, dict):
            continue
        skill = workflow.parent.parent
        label = skill.relative_to(root).as_posix()
        for name in files:
            found.setdefault((skill / name).resolve(), []).append(label)
    return found


def refresh(root, run=None, locks=LOCKS):
    """Return note lines. Direct == pins move to the upgraded resolution, then the header is replayed with --upgrade."""
    root = Path(root).resolve()
    run = run or default_run
    entries = []
    for name in locks:
        path = root / name
        argv = header_argv(path.read_text(encoding="utf-8"))
        entries.append((path, tuple(argv), cwd_for(root, path, argv), path.read_bytes()))
    notes, done, changed = [], set(), []
    for path, argv, cwd, before in entries:
        key = (str(cwd), argv)
        if key in done:
            continue
        done.add(key)
        group = [item for item in entries if (str(item[2]), item[1]) == key]
        inputs, output = split_compile(argv)
        if output is None or len(inputs) != 1:
            raise SystemExit("lock header must name one input and an output file: " + rel(path, root))
        produced = resolve(cwd, output)
        primary = next(item for item in group if item[0].resolve() == produced)
        source = resolve(cwd, inputs[0])
        old = source.read_bytes()
        with tempfile.TemporaryDirectory(prefix="refresh-locks-") as tmp:
            temp_in = Path(tmp) / "requirements.txt"
            temp_out = Path(tmp) / "lock.txt"
            temp_in.write_text(relax(old.decode()), encoding="utf-8")
            run(upgrade_argv(list(argv), inputs[0], str(temp_in), str(temp_out)), cwd)
            found = versions(temp_out.read_text(encoding="utf-8"))
        rewritten, updates = apply_pins(old.decode(), found)
        new_bytes = rewritten.encode()
        if new_bytes != old:
            source.write_bytes(new_bytes)
            changed.append(source)
            notes.extend(
                f"advanced {rel(source, root)} {name} {was} -> {now}" for name, was, now in updates
            )
            for other, _, _, _ in group:
                sibling = other.parent / source.name
                if sibling.resolve() == source.resolve() or not sibling.is_file():
                    continue
                if sibling.read_bytes() == old:
                    sibling.write_bytes(new_bytes)
                    changed.append(sibling)
                    notes.append(f"copied {rel(sibling, root)} from {rel(source, root)}")
                else:
                    notes.append(f"REVIEW {rel(sibling, root)} was not a copy of {rel(source, root)}.")
        run(ensure_hashes(list(argv)), cwd)
        compiled = produced.read_bytes()
        notes.append(f"recompiled {rel(produced, root)}")
        for other, _, _, other_before in group:
            if other.resolve() == produced:
                continue
            if other_before == primary[3]:
                other.write_bytes(compiled)
                notes.append(f"copied {rel(other, root)} from {rel(produced, root)}")
            else:
                notes.append(
                    f"REVIEW {rel(other, root)} header matches {rel(produced, root)} but the locks differed."
                )
    snapped = snapshots(root)
    for path, _, _, before in entries:
        if path.read_bytes() != before:
            changed.append(path)
    reported = set()
    for path in changed:
        if path.resolve() in reported:
            continue
        owners = snapped.get(path.resolve(), [])
        if not owners:
            continue
        reported.add(path.resolve())
        notes.append(
            "REVIEW %s changed and is snapshotted by %s. Recompile that skill workflow.lock.json before check_skills is green."
            % (rel(path, root), ", ".join(owners))
        )
    return notes


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]).resolve() if args else Path(".").resolve()
    for line in refresh(root):
        print(line)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode or 1)
