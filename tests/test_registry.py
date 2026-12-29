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
import re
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


ADAPTERS = os.path.join(ROOT, "scripts", "generate_adapters.py")


def run_generator(repo, *args):
    return subprocess.run(
        [sys.executable, os.path.join(repo, "scripts", "generate_adapters.py"), *args],
        capture_output=True, text=True, timeout=60,
    )


def read_text(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


class AdapterTests(RepoCopyTestCase):
    FORBID = "DO NOT load `shared/user-profile.md`."

    def definition(self, slug):
        return os.path.join(self.repo, ".agents", "agents", slug + ".md")

    def test_check_passes_on_repository(self):
        res = run_generator(self.repo, "--check")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("out of date: 0", res.stdout)

    def test_definitions_exist_for_agents_with_boot(self):
        for slug in ("overlord", "research-analyst", "public-persona-example"):
            self.assertTrue(os.path.isfile(self.definition(slug)), slug)
            text = read_text(self.definition(slug))
            self.assertIn("name: " + slug, text)
            self.assertIn("bots/" + slug + "/BOOT.md", text)
        self.assertFalse(os.path.exists(self.definition("_template")))
        self.assertFalse(os.path.exists(self.definition("client-assistant-example")))

    def test_public_only_definition_forbids_profile(self):
        text = read_text(self.definition("public-persona-example"))
        self.assertIn("Identity mode: `public-only`", text)
        self.assertIn(self.FORBID, text)

    def test_separate_candidate_definition_forbids_profile(self):
        boot = os.path.join(self.repo, "bots", "client-assistant-example", "BOOT.md")
        write(boot, "# BOOT: Client Assistant Example\n\nIdentity mode: `separate-candidate`\n")
        res = run_generator(self.repo, "--check")
        self.assertEqual(res.returncode, 1)
        self.assertIn("out of date: .agents/agents/client-assistant-example.md", res.stdout)
        res = run_generator(self.repo)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        text = read_text(self.definition("client-assistant-example"))
        self.assertIn("Identity mode: `separate-candidate`", text)
        self.assertIn(self.FORBID, text)
        self.assertEqual(run_generator(self.repo, "--check").returncode, 0)

    def test_check_detects_edited_definition(self):
        append(self.definition("overlord"), "\nEdited by hand.\n")
        res = run_generator(self.repo, "--check")
        self.assertEqual(res.returncode, 1)
        self.assertIn("out of date: .agents/agents/overlord.md", res.stdout)

    def test_check_detects_missing_definition(self):
        os.remove(self.definition("research-analyst"))
        res = run_generator(self.repo, "--check")
        self.assertEqual(res.returncode, 1)
        self.assertIn("out of date: .agents/agents/research-analyst.md", res.stdout)

    def test_roster_mode_change_is_detected_and_regenerated(self):
        roster = os.path.join(self.repo, "ROSTER.md")
        text = read_text(roster)
        old = "| Research Analyst | `research-analyst` | Researches topics, compares sources, and writes short briefs | `private` |"
        self.assertIn(old, text)
        write(roster, text.replace(old, old.replace("| `private` |", "| `public-only` |")))
        self.assertEqual(run_generator(self.repo, "--check").returncode, 1)
        self.assertEqual(run_generator(self.repo).returncode, 0)
        self.assertIn(self.FORBID, read_text(self.definition("research-analyst")))
        self.assertEqual(run_generator(self.repo, "--check").returncode, 0)

    def test_stale_generated_definition_is_removed(self):
        stale = self.definition("retired-example")
        write(stale, "<!-- generated by scripts/generate_adapters.py; edit ROSTER.md instead -->\n")
        res = run_generator(self.repo, "--check")
        self.assertEqual(res.returncode, 1)
        self.assertIn("stale: .agents/agents/retired-example.md", res.stdout)
        self.assertEqual(run_generator(self.repo).returncode, 0)
        self.assertFalse(os.path.exists(stale))

    def test_skill_symlinks_point_to_shared_skills(self):
        for link in (
            os.path.join(ROOT, ".agents", "skills"),
            os.path.join(ROOT, ".claude", "skills"),
        ):
            self.assertTrue(os.path.islink(link), link)
            self.assertEqual(os.readlink(link), os.path.join("..", "shared", "skills"))
            self.assertTrue(os.path.isfile(os.path.join(link, "README.md")), link)

    def test_root_adapter_pointers(self):
        self.assertIn("adapters/README.md", read_text(os.path.join(self.repo, "AGENTS.md")))
        self.assertIn(".agents/skills/", read_text(os.path.join(self.repo, "AGENTS.md")))
        self.assertIn(".agents/agents/", read_text(os.path.join(self.repo, "AGENTS.md")))
        for name in ("CLAUDE.md", "GEMINI.md"):
            text = read_text(os.path.join(self.repo, name))
            self.assertTrue(text.startswith("@AGENTS.md"), name)
        settings = json.loads(read_text(os.path.join(self.repo, ".gemini", "settings.json")))
        self.assertEqual(settings["context"]["fileName"], ["AGENTS.md", "GEMINI.md"])
        copilot = read_text(os.path.join(self.repo, ".github", "copilot-instructions.md"))
        for ref in ("AGENTS.md", "ROSTER.md", "bots/<slug>/BOOT.md"):
            self.assertIn(ref, copilot)
        for guide in (
            "README.md", "grok-bot.md", "claude.md", "gemini.md",
            "muse-code.md", "chatgpt-codex.md", "copilot.md",
        ):
            self.assertTrue(os.path.isfile(os.path.join(self.repo, "adapters", guide)), guide)


UPDATE_CHECKER = os.path.join(ROOT, "scripts", "check_framework_update.py")
update_checker = load_module("check_framework_update", UPDATE_CHECKER)

SAMPLE_CHANGELOG = """# Changelog

## Versioning rules

- MAJOR: breaking changes.

## [1.2.0] - 2027-01-10

### Added

- New starter memory.

## [1.1.1] - 2027-01-03

### Fixed

- Typo in README.

## [1.1.0] - 2026-12-27

### Added

- Adapter layer.

## [1.0.0] - 2026-12-26

### Added

- Initial release.
"""


class FrameworkUpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="overlord-update-")
        self.local = os.path.join(self.tmp, "local")
        self.upstream = os.path.join(self.tmp, "upstream")
        os.makedirs(self.local)
        os.makedirs(self.upstream)
        write(os.path.join(self.upstream, "CHANGELOG.md"), SAMPLE_CHANGELOG)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_check(self, local_version, upstream_version, *args):
        write(os.path.join(self.local, "VERSION"), local_version + "\n")
        write(os.path.join(self.upstream, "VERSION"), upstream_version + "\n")
        res = subprocess.run(
            [sys.executable, UPDATE_CHECKER, "--repo", self.local,
             "--upstream-dir", self.upstream, "--json", *args],
            capture_output=True, text=True, timeout=60,
        )
        data = json.loads(res.stdout) if res.stdout.strip().startswith("{") else None
        return res.returncode, data, res

    def test_parse_semver_accepts_plain_and_v_prefixed(self):
        self.assertEqual(update_checker.parse_semver("1.2.3\n"), (1, 2, 3))
        self.assertEqual(update_checker.parse_semver("v0.10.4"), (0, 10, 4))

    def test_parse_semver_rejects_invalid_versions(self):
        for bad in ("", "1.2", "1.2.3.4", "01.2.3", "1.2.3-beta", "one.two.three", "1.2.x"):
            with self.assertRaises(update_checker.UpdateCheckError, msg=bad):
                update_checker.parse_semver(bad)

    def test_classification(self):
        cases = {
            ((1, 1, 0), (1, 1, 0)): "up-to-date",
            ((1, 2, 0), (1, 1, 0)): "ahead",
            ((2, 0, 0), (1, 9, 9)): "ahead",
            ((1, 1, 0), (1, 1, 1)): "patch",
            ((1, 1, 0), (1, 2, 0)): "minor",
            ((1, 1, 5), (1, 2, 0)): "minor",
            ((1, 9, 9), (2, 0, 0)): "major",
        }
        for (local, upstream), expected in cases.items():
            self.assertEqual(update_checker.classify(local, upstream), expected, (local, upstream))

    def test_up_to_date_exits_zero(self):
        code, data, _ = self.run_check("1.1.0", "1.1.0")
        self.assertEqual(code, 0)
        self.assertEqual(data["status"], "up-to-date")
        self.assertFalse(data["update_available"])
        self.assertEqual(data["changelog"], "")

    def test_ahead_exits_zero(self):
        code, data, _ = self.run_check("1.2.0", "1.1.0")
        self.assertEqual(code, 0)
        self.assertEqual(data["status"], "ahead")

    def test_patch_update_exits_ten_with_only_patch_entry(self):
        code, data, _ = self.run_check("1.1.0", "1.1.1", "--check")
        self.assertEqual(code, 10)
        self.assertEqual(data["status"], "patch")
        self.assertIn("Typo in README.", data["changelog"])
        self.assertNotIn("New starter memory.", data["changelog"])
        self.assertNotIn("Adapter layer.", data["changelog"])

    def test_minor_update_lists_entries_between_versions_newest_first(self):
        code, data, _ = self.run_check("1.0.0", "1.2.0")
        self.assertEqual(code, 10)
        self.assertEqual(data["status"], "minor")
        changelog = data["changelog"]
        self.assertIn("New starter memory.", changelog)
        self.assertIn("Typo in README.", changelog)
        self.assertIn("Adapter layer.", changelog)
        self.assertNotIn("Initial release.", changelog)
        self.assertLess(changelog.index("New starter memory."), changelog.index("Adapter layer."))
        self.assertEqual(data["upgrade_guide"], "UPGRADING.md")

    def test_major_update(self):
        code, data, _ = self.run_check("0.9.0", "1.0.0")
        self.assertEqual(code, 10)
        self.assertEqual(data["status"], "major")
        self.assertIn("Initial release.", data["changelog"])

    def test_text_output_points_to_upgrading_guide(self):
        write(os.path.join(self.local, "VERSION"), "1.0.0\n")
        write(os.path.join(self.upstream, "VERSION"), "1.1.0\n")
        res = subprocess.run(
            [sys.executable, UPDATE_CHECKER, "--repo", self.local, "--upstream-dir", self.upstream],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(res.returncode, 10)
        self.assertIn("minor update available", res.stdout)
        self.assertIn("Adapter layer.", res.stdout)
        self.assertIn("UPGRADING.md", res.stdout)

    def test_invalid_local_version_exits_two(self):
        code, data, res = self.run_check("not-a-version", "1.1.0")
        self.assertEqual(code, 2)
        self.assertEqual(data["status"], "error")

    def test_invalid_upstream_version_exits_two(self):
        code, data, res = self.run_check("1.1.0", "1.1")
        self.assertEqual(code, 2)
        self.assertEqual(data["status"], "error")

    def test_missing_upstream_version_exits_two(self):
        write(os.path.join(self.local, "VERSION"), "1.1.0\n")
        res = subprocess.run(
            [sys.executable, UPDATE_CHECKER, "--repo", self.local,
             "--upstream-dir", os.path.join(self.tmp, "missing"), "--json"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(res.returncode, 2)
        self.assertEqual(json.loads(res.stdout)["status"], "error")

    def test_missing_upstream_changelog_still_reports_update(self):
        os.remove(os.path.join(self.upstream, "CHANGELOG.md"))
        code, data, _ = self.run_check("1.0.0", "1.1.0")
        self.assertEqual(code, 10)
        self.assertEqual(data["changelog"], "")

    def test_invalid_upstream_slug_exits_two(self):
        write(os.path.join(self.local, "VERSION"), "1.1.0\n")
        res = subprocess.run(
            [sys.executable, UPDATE_CHECKER, "--repo", self.local, "--upstream", "not a slug", "--json"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(res.returncode, 2)


class VersioningFilesTests(unittest.TestCase):
    def test_version_file_is_valid_semver(self):
        version = read_text(os.path.join(ROOT, "VERSION")).strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertEqual(update_checker.format_semver(update_checker.parse_semver(version)), version)

    def test_changelog_documents_current_version_and_rules(self):
        version = read_text(os.path.join(ROOT, "VERSION")).strip()
        changelog = read_text(os.path.join(ROOT, "CHANGELOG.md"))
        self.assertIn("## [" + version + "]", changelog)
        for rule in ("MAJOR", "MINOR", "PATCH"):
            self.assertIn(rule, changelog)

    def test_upgrade_and_routine_files_exist(self):
        upgrading = read_text(os.path.join(ROOT, "UPGRADING.md"))
        self.assertIn("memory.md", upgrading)
        self.assertIn("rules.md", upgrading)
        self.assertIn("shared/user-profile.md", upgrading)
        routine = read_text(os.path.join(ROOT, "routines", "weekly-framework-update-check.md"))
        self.assertIn("0 9 * * 1", routine)
        self.assertIn("scripts/check_framework_update.py", routine)

    def test_guardrails_prefer_self_documenting_code(self):
        guardrails = read_text(os.path.join(ROOT, "shared", "global-guardrails.md"))
        self.assertIn("Self-documenting code over comments", guardrails)

    def test_repository_reports_up_to_date_against_itself(self):
        res = subprocess.run(
            [sys.executable, UPDATE_CHECKER, "--upstream-dir", ROOT, "--json"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(json.loads(res.stdout)["status"], "up-to-date")


def parse_front_matter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing opening front matter marker")
    fields = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return fields
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        if not separator or not key.strip():
            raise ValueError("front matter line is not a key and value: " + line)
        fields[key.strip()] = value.strip().strip('"')
    raise ValueError("missing closing front matter marker")


def private_identifier_patterns():
    words = [
        "R" + "ob", "Cor" + "rin", "Brock" + "schmidt", "Fr" + "ed",
        "generel" + "spaz", "Insta" + "cart", "Cost" + "co", "Mey" + "er",
        "Season" + "ed", "Tab" + "les", "1Pq" + "kY", "drive" + ".google",
    ]
    patterns = [(word, re.compile(r"(?i)(?<![A-Za-z0-9])" + re.escape(word))) for word in words]
    patterns.append(("at sign", re.compile(chr(64))))
    patterns.append(("id-like string", re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{25,}(?![A-Za-z0-9_-])")))
    return patterns


class SharedSkillPatternTests(unittest.TestCase):
    SKILL_FILES = (
        os.path.join("shared", "skills", "recipe-lookup", "SKILL.md"),
        os.path.join("shared", "skills", "pantry-ledger", "SKILL.md"),
    )
    PATTERN_FILES = SKILL_FILES + (
        os.path.join("shared", "skills", "pantry-ledger", "SCHEMA.md"),
        os.path.join("shared", "skills", "pantry-ledger", "examples", "items.md"),
        os.path.join("shared", "skills", "pantry-ledger", "examples", "log.md"),
        os.path.join("shared", "skills", "pantry-ledger", "examples", "spend.md"),
    )

    def read(self, relative):
        return read_text(os.path.join(ROOT, relative))

    def test_new_files_exist(self):
        for relative in self.PATTERN_FILES:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, relative)), relative)

    def test_skill_front_matter_parses(self):
        for relative in self.SKILL_FILES:
            fields = parse_front_matter(self.read(relative))
            self.assertTrue(fields.get("name"), relative)
            self.assertTrue(fields.get("description"), relative)

    def test_front_matter_parser_rejects_missing_markers(self):
        with self.assertRaises(ValueError):
            parse_front_matter("# No front matter\n")
        with self.assertRaises(ValueError):
            parse_front_matter("---\nname: unclosed\n")

    def test_recipe_lookup_rules(self):
        skill = self.read(self.SKILL_FILES[0])
        for phrase in (
            "recipe-index.md", "gluten_free", "unknown", "needs-check",
            "Never edit, rename, move, or delete", "owner bot",
            "Never invent a missing amount", "say so and stop", "cite",
        ):
            self.assertIn(phrase, skill, phrase)
        for field in ("title", "source", "tags", "servings", "times"):
            self.assertIn(field, skill, field)

    def test_pantry_ledger_rules(self):
        skill = self.read(self.SKILL_FILES[1])
        for phrase in (
            "only writer", "Read only", "Spend", "append-only",
            "ordered", "purchased", "reserved", "consumed", "expired", "tossed", "corrected",
            "Cart approval", "Receipt email", "Meal marked cooked", "photo",
            "Out of X", "Used the last X", "Weekly expiry sweep",
            "normalized_name", "use_by", "Process each order id once",
            "minus on-hand minus reserved", "receipt totals", "Waste",
        ):
            self.assertIn(phrase, skill, phrase)

    def test_pantry_schema_is_versioned_and_lists_fields(self):
        schema = self.read(os.path.join("shared", "skills", "pantry-ledger", "SCHEMA.md"))
        match = re.search(r"Schema version: `(\d+\.\d+\.\d+)`", schema)
        self.assertIsNotNone(match)
        self.assertIn("may change", schema)
        self.assertIn("SemVer", schema)
        for field in (
            "ts", "item", "normalized_name", "qty", "unit", "category",
            "location", "use_by", "source", "ref", "price", "actor",
        ):
            self.assertIn("`" + field + "`", schema, field)
        for tab in ("Log tab", "Items tab", "Spend tab"):
            self.assertIn(tab, schema, tab)

    def test_example_data_is_labeled_fictional(self):
        for name in ("items.md", "log.md", "spend.md"):
            example = self.read(os.path.join("shared", "skills", "pantry-ledger", "examples", name))
            self.assertIn("EXAMPLE DATA (fictional)", example, name)
            self.assertIn("| --- |", example, name)

    def test_new_files_contain_no_private_identifiers(self):
        for relative in self.PATTERN_FILES:
            text = self.read(relative)
            for label, pattern in private_identifier_patterns():
                self.assertIsNone(pattern.search(text), relative + " contains " + label)

    def test_private_identifier_patterns_detect_leaks(self):
        leaks = ["R" + "ob", "someone" + chr(64) + "example.test", "A" * 30]
        for leak in leaks:
            hits = [label for label, pattern in private_identifier_patterns() if pattern.search(leak)]
            self.assertTrue(hits, leak)

    def test_skills_index_and_release_notes_point_to_new_skills(self):
        index = self.read(os.path.join("shared", "skills", "README.md"))
        self.assertIn("shared/skills/recipe-lookup/SKILL.md", index)
        self.assertIn("shared/skills/pantry-ledger/SKILL.md", index)
        version = self.read("VERSION").strip()
        self.assertEqual(version, "1.2.0")
        self.assertIn("shared/skills/pantry-ledger/", self.read("CHANGELOG.md"))
        self.assertIn("1.1.0 to 1.2.0", self.read("UPGRADING.md"))


if __name__ == "__main__":
    unittest.main()
