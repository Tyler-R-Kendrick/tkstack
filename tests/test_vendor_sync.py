"""Re-sync vendored snapshots against temporary git repositories."""

import hashlib
import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from skill_roots import load  # noqa: E402

sync = load("vendor_sync_test", ROOT / "integrations/vendor_sync.py")
URL = "https://github.com/example/repo"
MIT = "Permission is hereby granted, free of charge.\n"
APACHE = "Apache License\nVersion 2.0, January 2004\n"


def blob(content):
    return hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()


def tracked(root):
    found = {}
    for path in root.rglob("*"):
        if ".tkstack" in path.parts or ".git" in path.parts or path.name.startswith("vendor-sync-"):
            continue
        if path.is_symlink():
            found[path.relative_to(root).as_posix()] = ("link", os.readlink(path))
        elif path.is_file():
            found[path.relative_to(root).as_posix()] = ("file", path.read_bytes(), path.stat().st_mode & 0o777)
    return found


class VendorSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)
        self.upstream = self.work / "upstream"
        self.checkout = self.work / "checkout"
        self.upstream.mkdir()
        self.checkout.mkdir()
        subprocess.run(["git", "init", "-q", "--initial-branch=main", str(self.upstream)], check=True)
        self.env = patch.dict(os.environ, {"GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "url." + self.upstream.as_uri() + ".insteadOf", "GIT_CONFIG_VALUE_0": URL + ".git"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def commit(self, message):
        subprocess.run(["git", "-C", str(self.upstream), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.upstream), "-c", "user.name=Fixture", "-c",
                        "user.email=fixture@example.invalid", "commit", "-qm", message], check=True)
        return subprocess.check_output(["git", "-C", str(self.upstream), "rev-parse", "HEAD"], text=True).strip()

    def write_upstream(self, rel, text, mode=0o644):
        path = self.upstream / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)

    def seed(self, revision):
        vendor = self.checkout / "vendor" / "example"
        shutil.copytree(self.upstream, vendor, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        entry = {"repository": URL, "revision": revision, "path": ".", "version": "1.0.0", "license": "MIT",
                 "evaluation": "fixture", "files": sync.file_records(vendor)}
        text = json.dumps({"version": 1, "sources": {"example": entry}}, indent=2) + "\n"
        (self.checkout / "sources.lock.json").write_text(text)
        return vendor

    def run_sync(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sync, "tool_root", lambda: self.checkout), redirect_stdout(stdout), redirect_stderr(stderr):
            code = sync.main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def pin(self, extra=False):
        self.write_upstream("README.md", "first\n")
        self.write_upstream("package.json", '{"name": "example", "version": "1.0.0"}\n')
        self.write_upstream("LICENSE", MIT)
        if extra:
            self.write_upstream("extra.txt", "remove me\n")
            self.write_upstream("bin/run", "#!/bin/sh\necho ok\n", 0o755)
            (self.upstream / "docs").mkdir()
            (self.upstream / "docs" / "link").symlink_to("../README.md")
        revision = self.commit("first")
        self.seed(revision)
        return revision

    def test_sync_updates_revision_blobs_and_removes_deleted_files(self):
        self.pin(extra=True)
        self.write_upstream("README.md", "second\n")
        (self.upstream / "extra.txt").unlink()
        self.write_upstream("package.json", '{"name": "example", "version": "1.1.0"}\n')
        self.write_upstream("unselected.txt", "skip\n")
        second = self.commit("second")
        code, _out, err = self.run_sync("--source", "example")
        self.assertEqual(code, 0, err)
        self.assertNotIn("WARNING", err)
        entry = json.loads((self.checkout / "sources.lock.json").read_text())["sources"]["example"]
        vendor = self.checkout / "vendor" / "example"
        self.assertEqual(entry["revision"], second)
        self.assertEqual([entry["version"], entry["license"], entry["evaluation"]], ["1.1.0", "MIT", "fixture"])
        self.assertEqual(list(entry)[-2:], ["evaluation", "files"])
        self.assertNotIn("extra.txt", entry["files"])
        self.assertNotIn("unselected.txt", entry["files"])
        self.assertFalse((vendor / "extra.txt").exists() or (vendor / "unselected.txt").exists())
        self.assertEqual((vendor / "README.md").read_text(), "second\n")
        self.assertEqual(entry["files"]["README.md"], {"git_blob": blob(b"second\n"), "mode": "100644"})
        self.assertEqual(entry["files"]["bin/run"]["mode"], "100755")
        self.assertTrue((vendor / "bin/run").stat().st_mode & 0o111)
        self.assertEqual(entry["files"]["docs/link"], {"git_blob": blob(b"../README.md"), "mode": "120000"})
        self.assertEqual(os.readlink(vendor / "docs" / "link"), "../README.md")

    def test_license_change_blocks_until_accepted(self):
        self.pin()
        before = tracked(self.checkout)
        self.write_upstream("LICENSE", APACHE)
        self.commit("license")
        code, _out, err = self.run_sync("--source", "example")
        self.assertEqual(code, 1)
        self.assertIn("WARNING", err)
        self.assertIn("--accept-license-change example", err)
        self.assertIn("Apache-2.0", err)
        self.assertEqual(tracked(self.checkout), before)
        self.assertEqual((self.checkout / "vendor/example/LICENSE").read_text(), MIT)
        code, _out, err = self.run_sync("--source", "example", "--accept-license-change", "example")
        self.assertEqual(code, 0, err)
        entry = json.loads((self.checkout / "sources.lock.json").read_text())["sources"]["example"]
        self.assertEqual(entry["license"], "Apache-2.0")
        self.assertIn("Apache License", (self.checkout / "vendor/example/LICENSE").read_text())
        self.assertEqual(entry["files"]["LICENSE"]["git_blob"], blob(APACHE.encode()))

    def test_check_reports_drift_without_writing(self):
        first = self.pin()
        self.write_upstream("README.md", "two\n")
        second = self.commit("second")
        before = tracked(self.checkout)
        self.assertFalse((self.checkout / ".tkstack").exists())
        code, out, err = self.run_sync("--check")
        self.assertEqual(code, 1, err)
        self.assertIn(f"DRIFT example lock={first} upstream={second}", out)
        self.assertEqual(tracked(self.checkout), before)
        self.assertFalse((self.checkout / ".tkstack").exists())
        path = self.checkout / "sources.lock.json"
        lock = json.loads(path.read_text())
        lock["sources"]["example"]["revision"] = second
        path.write_text(json.dumps(lock, indent=2) + "\n")
        code, out, err = self.run_sync("--check")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "ok")
        self.assertFalse((self.checkout / ".tkstack").exists())

    def test_dry_run_does_not_write_vendor_or_lock(self):
        first = self.pin()
        self.write_upstream("README.md", "two\n")
        second = self.commit("second")
        before = tracked(self.checkout)
        code, out, err = self.run_sync("--dry-run", "--source", "example")
        self.assertEqual(code, 0, err)
        self.assertIn(f"dry-run example {first} {second}", out)
        self.assertEqual(tracked(self.checkout), before)
        self.assertEqual((self.checkout / "vendor/example/README.md").read_text(), "first\n")
        entry = json.loads((self.checkout / "sources.lock.json").read_text())["sources"]["example"]
        self.assertEqual(entry["revision"], first)


    def test_failed_verification_restores_vendor_and_lock(self):
        first = self.pin(extra=True)
        self.write_upstream("README.md", "changed\n")
        (self.upstream / "extra.txt").unlink()
        self.commit("second")
        before = tracked(self.checkout)
        with patch.object(sync.install_module(), "verify_vendor", side_effect=ValueError("simulated verify failure")):
            code, _out, err = self.run_sync("--source", "example")
        self.assertEqual(code, 1)
        self.assertIn("simulated verify failure", err)
        self.assertEqual(tracked(self.checkout), before)
        self.assertEqual((self.checkout / "vendor/example/README.md").read_text(), "first\n")
        self.assertEqual((self.checkout / "vendor/example/extra.txt").read_text(), "remove me\n")
        self.assertEqual(json.loads((self.checkout / "sources.lock.json").read_text())["sources"]["example"]["revision"], first)

    def test_version_tracks_the_manifest_that_explains_the_lock(self):
        specs = (
            ("VERSION", "0.14.0\n", "0.15.0\n", "0.14.0", "0.15.0"),
            ("pyproject.toml", '[project]\nversion="0.2.0"\n', '[project]\nversion="0.3.0"\n', "post-0.2.0-source", "post-0.3.0-source"),
            ("Cargo.toml", '[package]\nversion="0.49.0"\n[dependencies]\nserde="1"\n',
             '[package]\nversion="0.50.0"\n[dependencies]\nserde="1"\n', "0.49.0-source", "0.50.0-source"),
            ("plugins/demo/.claude-plugin/plugin.json", '{"version":"1.0.0"}', '{"version":"1.1.0"}', "1.0.0-plugin", "1.1.0-plugin"),
            ("packages/landmines/package.json", '{"version":"0.1.0"}', '{"version":"0.2.0"}', "0.1.0", "0.2.0"),
        )
        for index, (rel, old, new, recorded, expected) in enumerate(specs):
            old_tree, new_tree = self.work / f"o{index}", self.work / f"n{index}"
            for tree, text in ((old_tree, old), (new_tree, new)):
                path = tree / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            entry = {"version": recorded}
            self.assertIsNone(sync.refresh_version("demo", entry, old_tree, new_tree))
            self.assertEqual(entry["version"], expected)
        entry = {"version": "9.9.9"}
        warning = sync.refresh_version("demo", entry, self.work / "o0", self.work / "n0")
        self.assertEqual(entry["version"], "9.9.9")
        self.assertIn("9.9.9", warning)
