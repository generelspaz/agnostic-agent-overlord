#!/usr/bin/env python3
"""Secret and identity-isolation scanner for an Agnostic Agent Overlord registry.

Python 3 standard library only.

Checks:
  1. Common secret patterns across the whole repository (cloud keys,
     GitHub/OpenAI/Anthropic/Slack/Discord tokens, Google API keys, private
     key blocks, JWTs, and quoted credential assignments).
  2. Secret-bearing filenames and directories (.env, *.pem, *.key, *.p12,
     *.pfx, secrets/).
  3. Identity isolation for isolated agent folders (identity mode
     "public-only" or "separate-candidate"):
       - generic patterns: email addresses and LinkedIn profile URLs;
       - your own private identity terms (real name, employer, home town,
         and so on), if you configure them;
       - instructions that tell the agent to load shared/user-profile.md
         (lines that say not to load it, such as "DO NOT load", are fine).

Configuring private identity terms
----------------------------------
No private terms are built in, so this template ships with an empty default
list. Add your own terms in either or both of these places:

  - Environment variable AGENT_OVERLORD_PRIVATE_TERMS, comma-separated:

        export AGENT_OVERLORD_PRIVATE_TERMS="Jane Example,Example Corp,Exampletown"

    In GitHub Actions, store the same value as a repository secret named
    AGENT_OVERLORD_PRIVATE_TERMS (the bundled workflow passes it through).

  - File scripts/private_terms.txt, one term per line. Lines starting with
    "#" are comments. The file is listed in .gitignore so your private terms
    never get committed. Use --private-terms FILE to point at another file.

Terms are matched case-insensitively on word boundaries, so "Ann" does not
match "announce".

Configuring isolated agent folders
----------------------------------
Isolated folders are discovered automatically from ROSTER.md: every table row
whose identity mode contains "public-only" or "separate-candidate" adds
bots/<slug>/ to the isolation check. You can add more folders with:

  - scripts/isolation.json, for example:

        {"isolated_dirs": ["bots/another-public-bot"]}

  - Environment variable AGENT_OVERLORD_ISOLATED_DIRS, comma-separated paths.

Usage:
  python3 scripts/check_secrets.py [PATH] [--private-terms FILE] [--json]

Exit codes: 0 = clean, 1 = findings, 2 = usage error.
"""

import argparse
import json
import os
import re
import sys

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
TEXT_EXT = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".py", ".sh", ".toml", ".cfg",
    ".ini", ".csv", ".html", ".xml", ".env", "",
}
MAX_BYTES = 2_000_000

# Secret patterns. Prefixes are built from pieces so this file does not match itself.
_GH_PREFIXES = ["gh" + "p_", "gh" + "o_", "gh" + "u_", "gh" + "s_", "gh" + "r_"]

SECRET_PATTERNS = [
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:" + "|".join(_GH_PREFIXES) + r")[A-Za-z0-9]{30,}\b")),
    ("github_fine_grained_pat", re.compile(r"\bgithub" + r"_pat_[A-Za-z0-9_]{30,}\b")),
    ("openai_or_anthropic_key", re.compile(r"\bsk" + r"-(?:proj-|ant-[A-Za-z0-9]+-)?[A-Za-z0-9_-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox" + r"[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("slack_webhook", re.compile(r"hooks\.slack\.com/services/T[A-Za-z0-9]+/B[A-Za-z0-9]+/[A-Za-z0-9]+")),
    ("discord_bot_token", re.compile(r"\b[MNO][A-Za-z0-9_-]{23,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b")),
    ("discord_webhook", re.compile(r"discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]+")),
    ("google_api_key", re.compile(r"\bAIza" + r"[0-9A-Za-z_-]{35}\b")),
    ("private_key_block", re.compile(r"-----" + r"BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY" + r"-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("credential_assignment", re.compile(
        r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)"
        r"\b\s*[:=]\s*['\"]([^'\"\s]{8,})['\"]"
    )),
]

PLACEHOLDER_VALUES = re.compile(
    r"(?i)^(?:<|\$|\{|x{4,}|\*{4,}|your[_-]|example|placeholder|changeme|redacted|none|null)"
)

SECRET_FILENAMES = [
    re.compile(r"^\.env(?:\..+)?$"),
    re.compile(r".*\.pem$"),
    re.compile(r".*\.key$"),
    re.compile(r".*\.p12$"),
    re.compile(r".*\.pfx$"),
]
SECRET_DIR_NAMES = {"secrets"}

# Generic isolation patterns applied to isolated agent folders.
GENERIC_ISOLATION_PATTERNS = [
    ("email_address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("linkedin_profile_url", re.compile(r"(?i)linkedin\.com/(?:in|pub)/")),
]

PROFILE_REF = re.compile(r"shared/user-profile(?:\.example)?\.md")
PROFILE_NEGATION = re.compile(
    r"(?i)\b(?:not|never|no|skip|skips|skipped|avoid|exclude|without|don't|do not)\b"
)

PRIVATE_TERMS_ENV = "AGENT_OVERLORD_PRIVATE_TERMS"
ISOLATED_DIRS_ENV = "AGENT_OVERLORD_ISOLATED_DIRS"
DEFAULT_TERMS_FILE = os.path.join("scripts", "private_terms.txt")
ISOLATION_CONFIG_FILE = os.path.join("scripts", "isolation.json")
ROSTER_FILE = "ROSTER.md"

# Built-in private identity terms. Intentionally empty: this template is
# generic. Configure your own terms through AGENT_OVERLORD_PRIVATE_TERMS or
# scripts/private_terms.txt (see the module docstring).
DEFAULT_PRIVATE_TERMS = []

ISOLATED_MODES = ("public-only", "separate-candidate")


def _split_commas(value):
    return [t.strip() for t in (value or "").split(",") if t.strip()]


def _dedupe(items):
    seen = set()
    out = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def load_private_terms(root, terms_file):
    terms = list(DEFAULT_PRIVATE_TERMS)
    terms.extend(_split_commas(os.environ.get(PRIVATE_TERMS_ENV, "")))
    candidates = []
    if terms_file:
        candidates.append(terms_file)
    else:
        default_path = os.path.join(root, DEFAULT_TERMS_FILE)
        if os.path.isfile(default_path):
            candidates.append(default_path)
    for path in candidates:
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    terms.append(line)
    return _dedupe(terms)


def roster_isolated_dirs(root):
    """Return bots/<slug> paths whose ROSTER.md identity mode is isolated."""
    path = os.path.join(root, ROSTER_FILE)
    found = []
    if not os.path.isfile(path):
        return found
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    slug_col = None
    mode_col = None
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            slug_col = None
            mode_col = None
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        lowered = [c.lower() for c in cells]
        if "slug" in lowered and any("identity" in c for c in lowered):
            slug_col = lowered.index("slug")
            mode_col = next(i for i, c in enumerate(lowered) if "identity" in c)
            continue
        if slug_col is None or mode_col is None:
            continue
        if max(slug_col, mode_col) >= len(cells):
            continue
        mode = cells[mode_col].lower()
        if not any(m in mode for m in ISOLATED_MODES):
            continue
        m = re.search(r"`([^`]+)`", cells[slug_col])
        slug = (m.group(1) if m else cells[slug_col]).strip().strip("/")
        if not slug or slug.startswith("<") or "/" in slug or slug.startswith("_"):
            continue
        found.append(os.path.join("bots", slug))
    return found


def config_isolated_dirs(root):
    path = os.path.join(root, ISOLATION_CONFIG_FILE)
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    dirs = data.get("isolated_dirs", []) if isinstance(data, dict) else data
    if not isinstance(dirs, list):
        raise ValueError("isolated_dirs must be a list")
    return [str(d).strip().strip("/") for d in dirs if str(d).strip()]


def load_isolated_dirs(root):
    dirs = roster_isolated_dirs(root)
    dirs.extend(config_isolated_dirs(root))
    dirs.extend(d.strip("/") for d in _split_commas(os.environ.get(ISOLATED_DIRS_ENV, "")))
    return _dedupe([os.path.normpath(d) for d in dirs])


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            yield os.path.join(dirpath, name)


def is_text_file(path):
    _, ext = os.path.splitext(path)
    return ext.lower() in TEXT_EXT or os.path.basename(path).startswith(".")


def read_text(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except (UnicodeDecodeError, OSError):
        return None


def scan(root, private_terms, isolated_dirs):
    findings = []
    files_scanned = 0
    isolated_roots = [os.path.normpath(os.path.join(root, d)) for d in isolated_dirs]
    terms_path = os.path.normpath(os.path.join(root, DEFAULT_TERMS_FILE))
    term_patterns = [
        (t, re.compile(r"(?i)(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])"))
        for t in private_terms
    ]

    for path in iter_files(root):
        rel = os.path.relpath(path, root)
        base = os.path.basename(path)
        parts = set(rel.split(os.sep)[:-1])

        if any(p.match(base) for p in SECRET_FILENAMES) or (parts & SECRET_DIR_NAMES):
            findings.append({"file": rel, "line": 0, "kind": "secret_filename", "detail": base})

        # The local private terms file holds private terms by design; never scan it.
        if os.path.normpath(path) == terms_path:
            continue

        if not is_text_file(path):
            continue
        text = read_text(path)
        if text is None:
            continue
        files_scanned += 1

        norm = os.path.normpath(path)
        in_isolated = any(norm == ir or norm.startswith(ir + os.sep) for ir in isolated_roots)

        for lineno, line in enumerate(text.splitlines(), start=1):
            for kind, pattern in SECRET_PATTERNS:
                for m in pattern.finditer(line):
                    if kind == "credential_assignment":
                        value = m.group(1)
                        if PLACEHOLDER_VALUES.match(value):
                            continue
                    findings.append({"file": rel, "line": lineno, "kind": kind, "detail": "secret pattern"})

            if in_isolated:
                for term, pattern in term_patterns:
                    if pattern.search(line):
                        findings.append({
                            "file": rel, "line": lineno,
                            "kind": "identity_isolation",
                            "detail": "private identity term in isolated agent folder",
                        })
                for kind, pattern in GENERIC_ISOLATION_PATTERNS:
                    if pattern.search(line):
                        findings.append({
                            "file": rel, "line": lineno,
                            "kind": "identity_isolation",
                            "detail": kind + " in isolated agent folder",
                        })
                if PROFILE_REF.search(line) and not PROFILE_NEGATION.search(line):
                    findings.append({
                        "file": rel, "line": lineno,
                        "kind": "identity_isolation",
                        "detail": "isolated agent folder references shared/user-profile.md without a negation",
                    })

    return files_scanned, findings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Scan for secrets and identity-isolation leaks.")
    parser.add_argument("path", nargs="?", default=".", help="Repository root to scan (default: .)")
    parser.add_argument("--private-terms", help="File with private identity terms, one per line")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    parser.add_argument("--list-isolated", action="store_true", help="Print the isolated agent folders and exit")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.path)
    if not os.path.isdir(root):
        print("error: not a directory: " + args.path, file=sys.stderr)
        return 2

    try:
        private_terms = load_private_terms(root, args.private_terms)
        isolated_dirs = load_isolated_dirs(root)
    except FileNotFoundError as exc:
        print("error: private terms file not found: " + str(exc), file=sys.stderr)
        return 2
    except (ValueError, OSError) as exc:
        print("error: could not read isolation config: " + str(exc), file=sys.stderr)
        return 2

    if args.list_isolated:
        for d in isolated_dirs:
            print(d)
        return 0

    files_scanned, findings = scan(root, private_terms, isolated_dirs)

    if args.json:
        print(json.dumps({
            "files_scanned": files_scanned,
            "private_terms_loaded": len(private_terms),
            "isolated_dirs": isolated_dirs,
            "findings": findings,
            "result": "FAIL" if findings else "PASS",
        }, indent=2))
    else:
        print("agnostic-agent-overlord secret and identity check")
        print("  files scanned: " + str(files_scanned))
        print("  isolated agent folders: " + (", ".join(isolated_dirs) if isolated_dirs else "none"))
        if private_terms:
            print("  private identity terms loaded: " + str(len(private_terms)))
        else:
            print("  notice: no private identity terms configured; isolation check used generic patterns only")
        if findings:
            print("  findings: " + str(len(findings)))
            for f in findings:
                print("    " + f["file"] + ":" + str(f["line"]) + " [" + f["kind"] + "] " + f["detail"])
            print("RESULT: FAIL")
        else:
            print("  findings: 0")
            print("RESULT: PASS")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
