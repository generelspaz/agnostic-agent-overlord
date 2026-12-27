#!/usr/bin/env python3
"""Offline unit tests for the registry scripts.

Python 3 standard library only. Run from the repository root:

    python3 -m unittest discover -s tests -v

Every test works on a temporary copy or fixture, never on a real remote.
Secret-shaped fixtures are assembled at runtime so this file does not trip
scripts/check_secrets.py itself.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "scripts", "check_secrets.py")
WATCHER = os.path.join(ROOT, "scripts", "auto_sync_watcher.py")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = load_module("check_secrets", CHECKER)


def run_checker(path, *args, env=None):
    full_env = dict(os.environ)
    full_env.pop("AGENT_OVERLORD_PRIVATE_TERMS", None)
    full_env.pop("AGENT_OVERLORD_ISOLATED_DIRS", None)
    if env:
        full_env.update(env)
    res = subprocess.run(
        [sys.executable, CHECKER, path, "--json", *args],
        capture_output=True, text=True, env=full_env, timeout=60,
    )
    data = None
    if res.stdout.strip().startswith("{"):
        data = json.loads(res.stdout)
    return res.returncode, data


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def append(path, text):
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(text)


class RepoCopyTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="overlord-test-")
        self.repo = os.path.join(self.tmp, "repo")
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns(".git", "__pycache__"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class CheckerTests(RepoCopyTestCase):
    def test_repository_passes(self):
        code, data = run_checker(self.repo)
        self.assertEqual(code, 0)
        self.assertEqual(data["result"], "PASS")
        self.assertEqual(data["findings"], [])
        self.assertGreaterEqual(data["files_scanned"], 29)

    def test_roster_marks_isolated_folders(self):
        dirs = checker.roster_isolated_dirs(self.repo)
        self.assertIn(os.path.join("bots", "public-persona-example"), dirs)
        self.assertIn(os.path.join("bots", "client-assistant-example"), dirs)
        self.assertNotIn(os.path.join("bots", "overlord"), dirs)
        self.assertNotIn(os.path.join("bots", "research-analyst"), dirs)

    def test_detects_cloud_key(self):
        fake = "AKIA" + "A" * 12 + "1234"
        write(os.path.join(self.repo, "notes.md"), "key " + fake + "\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("aws_access_key_id", [f["kind"] for f in data["findings"]])

    def test_detects_github_token(self):
        fake = "gh" + "p_" + "A1b2C3d4E5" * 4
        write(os.path.join(self.repo, "notes.md"), fake + "\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("github_token", [f["kind"] for f in data["findings"]])

    def test_detects_credential_assignment_but_allows_placeholder(self):
        path = os.path.join(self.repo, "config.txt")
        write(path, "password = " + chr(34) + "hunter2hunter2" + chr(34) + "\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("credential_assignment", [f["kind"] for f in data["findings"]])
        write(path, "password = " + chr(34) + "<your-password>" + chr(34) + "\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 0, data)

    def test_detects_secret_filename(self):
        write(os.path.join(self.repo, ".env"), "NOTHING=here\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("secret_filename", [f["kind"] for f in data["findings"]])

    def test_isolation_flags_email_in_public_folder(self):
        path = os.path.join(self.repo, "bots", "public-persona-example", "memory.md")
        append(path, "\n- Contact: " + "owner" + "@" + "example.com" + "\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 1)
        hits = [f for f in data["findings"] if f["kind"] == "identity_isolation"]
        self.assertTrue(hits)
        self.assertTrue(all(f["file"].startswith("bots/public-persona-example") for f in hits))

    def test_isolation_allows_email_in_private_folder(self):
        path = os.path.join(self.repo, "bots", "research-analyst", "memory.md")
        append(path, "\n- Contact: " + "owner" + "@" + "example.com" + "\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 0, data)

    def test_isolation_flags_profile_load_without_negation(self):
        path = os.path.join(self.repo, "bots", "public-persona-example", "rules.md")
        append(path, "\n- Load shared/user-profile.md at boot.\n")
        code, data = run_checker(self.repo)
        self.assertEqual(code, 1)
        self.assertTrue(any("without a negation" in f["detail"] for f in data["findings"]))

    def test_private_terms_from_env_and_file(self):
        path = os.path.join(self.repo, "bots", "public-persona-example", "memory.md")
        append(path, "\n- Works with Example Corp.\n")
        code, _ = run_checker(self.repo)
        self.assertEqual(code, 0)
        code, data = run_checker(self.repo, env={"AGENT_OVERLORD_PRIVATE_TERMS": "Example Corp"})
        self.assertEqual(code, 1)
        self.assertEqual(data["private_terms_loaded"], 1)
        terms = os.path.join(self.tmp, "terms.txt")
        write(terms, "# comment\nExample Corp\n")
        code, data = run_checker(self.repo, "--private-terms", terms)
        self.assertEqual(code, 1)

    def test_private_terms_respect_word_boundaries(self):
        path = os.path.join(self.repo, "bots", "public-persona-example", "memory.md")
        append(path, "\n- Announcement schedule.\n")
        code, _ = run_checker(self.repo, env={"AGENT_OVERLORD_PRIVATE_TERMS": "Ann"})
        self.assertEqual(code, 0)

    def test_missing_terms_file_is_usage_error(self):
        res = subprocess.run(
            [sys.executable, CHECKER, self.repo, "--private-terms", os.path.join(self.tmp, "missing.txt")],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(res.returncode, 2)

    def test_not_a_directory_is_usage_error(self):
        res = subprocess.run(
            [sys.executable, CHECKER, os.path.join(self.tmp, "nope")],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(res.returncode, 2)


class WatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="overlord-watcher-")
        cls._old = {k: os.environ.get(k) for k in ("AGENT_REPO_DIR", "AGENT_STATE_DIR", "AGENT_SKILLS_DIR")}
        os.environ["AGENT_REPO_DIR"] = cls.tmp
        os.environ["AGENT_STATE_DIR"] = os.path.join(cls.tmp, "state")
        os.environ.pop("AGENT_SKILLS_DIR", None)
        cls.watcher = load_module("auto_sync_watcher", WATCHER)

    @classmethod
    def tearDownClass(cls):
        for k, v in cls._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_scrub_dashes(self):
        em, en = chr(0x2014), chr(0x2013)
        out = self.watcher.scrub_dashes("a " + em + " b and 3" + en + "5")
        self.assertNotIn(em, out)
        self.assertNotIn(en, out)
        self.assertEqual(out, "a, b and 3-5")

    def test_summarize_groups_areas(self):
        msg = self.watcher.summarize(["bots/overlord/rules.md", "bots/overlord/memory.md", "README.md"])
        self.assertEqual(msg, "Auto-sync: updated README.md, bots/overlord")

    def test_temp_files_are_ignored(self):
        for name in (".sync-alert.log", "notes.md.swp", "x.tmp", ".DS_Store"):
            self.assertTrue(self.watcher.is_temp(name), name)
        self.assertFalse(self.watcher.is_temp("rules.md"))

    def test_remote_slug_parsing(self):
        cases = {
            "https://github.com/example-owner/agent-registry.git": "example-owner/agent-registry",
            "git@github.com:example-owner/agent-registry.git": "example-owner/agent-registry",
            "https://gitlab.com/example-owner/agent-registry.git": "",
        }
        original = self.watcher.git
        try:
            for url, expected in cases.items():
                self.watcher.git = lambda *a, _u=url, **k: subprocess.CompletedProcess(a, 0, _u + "\n", "")
                self.assertEqual(self.watcher.remote_repo_slug(), expected, url)
        finally:
            self.watcher.git = original

    def test_require_private_defaults_on(self):
        self.assertTrue(self.watcher.REQUIRE_PRIVATE)


if __name__ == "__main__":
    unittest.main()
