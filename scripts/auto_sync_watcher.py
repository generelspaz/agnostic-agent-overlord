#!/usr/bin/env python3
"""Change-triggered auto-sync watcher for an Agnostic Agent Overlord registry.

Python 3 standard library only.

Outbound (local changes to GitHub):
  Polls the registry for changes (ignoring .git, __pycache__, *.pyc,
  .sync-alert.log, and temp files) and, optionally, an external skills
  directory (<AGENT_SKILLS_DIR>/<skill-slug>/SKILL.md). After a change it
  waits for a quiet window so multi-file edits land in one commit, then:

    1. Copies changed external SKILL.md files into shared/skills/ (em and en
       dashes are replaced with plain punctuation).
    2. Stops if git status is clean (and pushes any unpushed local commits).
    3. If AGENT_REQUIRE_PRIVATE is on (the default), verifies with the GitHub
       CLI that the remote repository is still private.
    4. Runs scripts/check_secrets.py. On failure, aborts and appends a
       timestamped entry to .sync-alert.log (gitignored).
    5. Commits, pulls with rebase, and pushes to the remote branch.
       If the rebase fails, aborts it and pushes the commit to
       <AGENT_MODEL>/auto-sync-<stamp> instead. Never force-pushes.

Inbound (pushes from other models to GitHub):
  Every AGENT_PULL_INTERVAL seconds the watcher fetches the remote branch.
  When the remote is ahead and the working tree is clean, it fast-forwards
  (never merges, never rebases local work, never force-updates). When the
  remote is ahead and there are local changes, it leaves them alone; the next
  outbound pass rebases onto the remote before pushing. A GitHub webhook or
  Actions-triggered routine can also call --pull at any time for near-instant
  inbound sync.

Configuration (environment variables):
  AGENT_REPO_DIR         Registry clone. Default: the repository that
                         contains this script.
  AGENT_SKILLS_DIR       Optional external skills folder to mirror into
                         shared/skills/, for example ~/.agent-skills.
                         Default: unset (skills mirroring off).
  AGENT_REMOTE           Git remote name. Default: origin.
  AGENT_BRANCH           Branch to sync. Default: main.
  AGENT_REQUIRE_PRIVATE  1 (default) blocks pushes unless the GitHub repo is
                         confirmed private. Set 0 only for a registry that is
                         intentionally public and fully scrubbed.
  AGENT_MODEL            Prefix for fallback branches. Default: agent.
  AGENT_POLL_SECONDS     Local change poll interval. Default: 3.
  AGENT_DEBOUNCE_SECONDS Quiet window after the last change. Default: 15.
  AGENT_PULL_INTERVAL    Seconds between inbound remote checks. Default: 60.
                         Set 0 to disable inbound polling.
  AGENT_STATE_DIR        Where lock files go. Default: the system temp dir.

Git author and committer come from your own git config.

Usage:
  python3 scripts/auto_sync_watcher.py          # continuous daemon
  python3 scripts/auto_sync_watcher.py --once   # one outbound sync pass
  python3 scripts/auto_sync_watcher.py --pull   # one inbound fast-forward pull
"""

import argparse
import datetime
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _env(name, default=""):
    value = os.environ.get(name, "")
    return value if value.strip() else default


def _env_int(name, default):
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


def _env_flag(name, default=True):
    value = _env(name, "1" if default else "0").strip().lower()
    return value not in ("0", "false", "no", "off")


REPO = os.path.abspath(os.path.expanduser(_env("AGENT_REPO_DIR", os.path.dirname(SCRIPT_DIR))))
_skills = _env("AGENT_SKILLS_DIR", "")
SKILLS_SRC = os.path.abspath(os.path.expanduser(_skills)) if _skills else ""
SKILLS_DEST = os.path.join(REPO, "shared", "skills")
ALERT_LOG = os.path.join(REPO, ".sync-alert.log")
REMOTE = _env("AGENT_REMOTE", "origin")
BRANCH = _env("AGENT_BRANCH", "main")
REQUIRE_PRIVATE = _env_flag("AGENT_REQUIRE_PRIVATE", True)
MODEL = _env("AGENT_MODEL", "agent")
STATE_DIR = os.path.expanduser(_env("AGENT_STATE_DIR", tempfile.gettempdir()))

POLL_SECONDS = max(1, _env_int("AGENT_POLL_SECONDS", 3))
DEBOUNCE_SECONDS = max(0, _env_int("AGENT_DEBOUNCE_SECONDS", 15))
PULL_INTERVAL = max(0, _env_int("AGENT_PULL_INTERVAL", 60))
BLOCKED_RETRY_SECONDS = 300

_repo_key = "".join(c if c.isalnum() else "-" for c in REPO).strip("-")[-80:]
LOCK_FILE = os.path.join(STATE_DIR, "agent-overlord-watcher-" + _repo_key + ".lock")
DAEMON_LOCK_FILE = os.path.join(STATE_DIR, "agent-overlord-watcher-" + _repo_key + ".daemon.lock")

SKIP_DIRS = {".git", "__pycache__"}
TEMP_SUFFIXES = (".pyc", ".swp", ".swo", ".tmp", ".bak", "~")
TEMP_NAMES = {".sync-alert.log", ".DS_Store", "Thumbs.db"}


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    print("[" + now() + "] " + msg, flush=True)


def alert(msg):
    line = "[" + now() + " local] " + msg
    try:
        with open(ALERT_LOG, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError as exc:
        log("could not write alert log: " + str(exc))
    log("ALERT: " + msg)


def is_temp(name):
    if name in TEMP_NAMES:
        return True
    if name.startswith(".#") or name.startswith(".~"):
        return True
    return name.endswith(TEMP_SUFFIXES)


def snapshot():
    snap = {}
    for dirpath, dirnames, filenames in os.walk(REPO):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if is_temp(name):
                continue
            path = os.path.join(dirpath, name)
            try:
                st = os.stat(path)
            except OSError:
                continue
            snap[path] = (st.st_mtime_ns, st.st_size)
    if SKILLS_SRC and os.path.isdir(SKILLS_SRC):
        for entry in sorted(os.listdir(SKILLS_SRC)):
            path = os.path.join(SKILLS_SRC, entry, "SKILL.md")
            try:
                st = os.stat(path)
            except OSError:
                continue
            snap[path] = (st.st_mtime_ns, st.st_size)
    return snap


def scrub_dashes(text):
    em, en = chr(0x2014), chr(0x2013)
    text = text.replace(" " + em + " ", ", ").replace(em, ", ")
    text = text.replace(" " + en + " ", " to ").replace(en, "-")
    return text


def sync_skills():
    """Copy external SKILL.md files into shared/skills/. Returns changed slugs."""
    changed = []
    if not SKILLS_SRC or not os.path.isdir(SKILLS_SRC):
        return changed
    for entry in sorted(os.listdir(SKILLS_SRC)):
        src = os.path.join(SKILLS_SRC, entry, "SKILL.md")
        if not os.path.isfile(src):
            continue
        try:
            with open(src, "r", encoding="utf-8") as fh:
                content = scrub_dashes(fh.read())
        except (OSError, UnicodeDecodeError) as exc:
            alert("could not read skill " + src + ": " + str(exc))
            continue
        dest_dir = os.path.join(SKILLS_DEST, entry)
        dest = os.path.join(dest_dir, "SKILL.md")
        # Never overwrite a symlinked skill: the link is the single source of truth.
        if os.path.islink(dest) or os.path.islink(dest_dir):
            continue
        existing = None
        if os.path.isfile(dest):
            try:
                with open(dest, "r", encoding="utf-8") as fh:
                    existing = fh.read()
            except (OSError, UnicodeDecodeError):
                existing = None
        if existing == content:
            continue
        os.makedirs(dest_dir, exist_ok=True)
        tmp = dest + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp, dest)
        changed.append(entry)
    return changed


def git(*args, check=False):
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    res = subprocess.run(
        ["git", "-C", REPO] + list(args),
        capture_output=True, text=True, env=env, timeout=180,
    )
    if check and res.returncode != 0:
        raise RuntimeError("git " + " ".join(args) + " failed: " + (res.stderr or res.stdout).strip())
    return res


def remote_repo_slug():
    url = git("remote", "get-url", REMOTE).stdout.strip()
    if not url:
        return ""
    url = url[:-4] if url.endswith(".git") else url
    if "github.com" not in url:
        return ""
    tail = url.split("github.com", 1)[1].lstrip(":/")
    parts = [p for p in tail.split("/") if p]
    if len(parts) >= 2:
        return parts[0] + "/" + parts[1]
    return ""


def repo_is_private():
    if shutil.which("gh") is None:
        return False, "GitHub CLI (gh) is not installed, so privacy cannot be verified"
    slug = remote_repo_slug()
    cmd = ["gh", "repo", "view"] + ([slug] if slug else []) + ["--json", "isPrivate,visibility"]
    try:
        res = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=60)
        if res.returncode != 0:
            return False, "gh repo view failed: " + (res.stderr or res.stdout).strip()
        data = json.loads(res.stdout)
        ok = data.get("isPrivate") is True and data.get("visibility") == "PRIVATE"
        return ok, json.dumps(data)
    except Exception as exc:  # noqa: BLE001
        return False, "privacy check error: " + str(exc)


def changed_paths():
    res = git("status", "--porcelain", "-z", "--untracked-files=all")
    paths = []
    items = [x for x in res.stdout.split("\0") if x]
    i = 0
    while i < len(items):
        entry = items[i]
        status = entry[:2]
        path = entry[3:]
        paths.append(path)
        if status and status[0] in "RC":
            i += 1  # skip the original path of a rename/copy
            if i < len(items):
                paths.append(items[i])
        i += 1
    return paths


def summarize(paths):
    areas = []
    for p in paths:
        parts = p.split("/")
        if parts[0] in ("bots", "shared") and len(parts) > 2:
            area = parts[0] + "/" + parts[1]
        elif parts[0] in ("bots", "shared", "scripts", ".github") and len(parts) > 1:
            area = parts[0]
        else:
            area = parts[0]
        if area not in areas:
            areas.append(area)
    areas.sort()
    if len(areas) > 8:
        shown = areas[:8] + ["and " + str(len(areas) - 8) + " more"]
    else:
        shown = areas
    return "Auto-sync: updated " + ", ".join(shown)


def run_secret_check():
    res = subprocess.run(
        [sys.executable, os.path.join(REPO, "scripts", "check_secrets.py"), "."],
        cwd=REPO, capture_output=True, text=True, timeout=120,
    )
    return res.returncode, (res.stdout + res.stderr).strip()


def working_tree_dirty():
    return bool(git("status", "--porcelain", "--untracked-files=all").stdout.strip())


def current_branch():
    return git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def flush():
    """Run one outbound sync pass. Returns 'ok', 'clean', or 'blocked'."""
    synced = sync_skills()
    if synced:
        log("synced skills: " + ", ".join(synced))

    if not working_tree_dirty():
        if unpushed_commits():
            log("working tree clean, but local commits are not on " + REMOTE + "/" + BRANCH + "; pushing")
            return push_branch()
        log("nothing to commit")
        return "clean"

    if REQUIRE_PRIVATE:
        private, detail = repo_is_private()
        if not private:
            alert("ABORTED auto-sync: repository is not confirmed private (" + detail + ")")
            return "blocked"

    code, output = run_secret_check()
    if code != 0:
        alert("ABORTED auto-sync: check_secrets.py exited " + str(code) + ":\n" + output)
        return "blocked"

    branch = current_branch()
    if branch != BRANCH:
        alert("on branch '" + branch + "', not " + BRANCH + "; not committing automatically")
        return "blocked"

    paths = changed_paths()
    message = summarize(paths)
    git("add", "-A", check=True)
    commit = git("commit", "-q", "-m", message)
    if commit.returncode != 0:
        alert("commit failed: " + (commit.stderr or commit.stdout).strip())
        return "blocked"
    log("committed: " + message)

    return push_branch()


def unpushed_commits():
    git("fetch", "-q", REMOTE, BRANCH)
    res = git("rev-list", "--count", REMOTE + "/" + BRANCH + "..HEAD")
    try:
        return int(res.stdout.strip() or "0") > 0
    except ValueError:
        return False


def push_branch():
    branch = current_branch()
    if branch != BRANCH:
        alert("on branch '" + branch + "', not " + BRANCH + "; not pushing automatically")
        return "blocked"

    # Never publish commits that fail the secret and isolation check.
    code, output = run_secret_check()
    if code != 0:
        alert("ABORTED push: check_secrets.py exited " + str(code) + ":\n" + output)
        return "blocked"

    pull = git("pull", "--rebase", REMOTE, BRANCH)
    if pull.returncode != 0:
        git("rebase", "--abort")
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        fallback = MODEL + "/auto-sync-" + stamp
        push = git("push", REMOTE, "HEAD:refs/heads/" + fallback)
        if push.returncode == 0:
            alert("rebase onto " + REMOTE + "/" + BRANCH + " failed; pushed commit to " + fallback + " instead (no force-push)")
        else:
            alert("rebase failed and fallback push to " + fallback + " failed: " + (push.stderr or push.stdout).strip())
        return "blocked"

    push = git("push", REMOTE, "HEAD:" + BRANCH)
    if push.returncode != 0:
        alert("push to " + REMOTE + " " + BRANCH + " failed: " + (push.stderr or push.stdout).strip())
        return "blocked"
    log("pushed to " + REMOTE + " " + BRANCH + ": " + git("rev-parse", "--short", "HEAD").stdout.strip())
    return "ok"


def pull_remote():
    """Inbound sync: fast-forward to the remote branch when safe.

    Returns 'updated', 'current', 'deferred', or 'blocked'.
    """
    fetch = git("fetch", "-q", REMOTE, BRANCH)
    if fetch.returncode != 0:
        log("inbound fetch failed: " + (fetch.stderr or fetch.stdout).strip())
        return "blocked"
    branch = current_branch()
    if branch != BRANCH:
        return "deferred"
    behind = git("rev-list", "--count", "HEAD.." + REMOTE + "/" + BRANCH).stdout.strip()
    try:
        behind_n = int(behind or "0")
    except ValueError:
        behind_n = 0
    if behind_n == 0:
        return "current"
    if working_tree_dirty():
        log("remote is ahead by " + str(behind_n) + " commit(s), but there are local changes; deferring to the next outbound pass")
        return "deferred"
    ahead = git("rev-list", "--count", REMOTE + "/" + BRANCH + "..HEAD").stdout.strip()
    if ahead not in ("", "0"):
        log("local and remote " + BRANCH + " have diverged; deferring to the next outbound rebase")
        return "deferred"
    merge = git("merge", "--ff-only", "-q", REMOTE + "/" + BRANCH)
    if merge.returncode != 0:
        alert("inbound fast-forward failed: " + (merge.stderr or merge.stdout).strip())
        return "blocked"
    code, output = run_secret_check()
    if code != 0:
        alert("inbound update pulled, but check_secrets.py exited " + str(code) + ":\n" + output)
    log("pulled " + str(behind_n) + " inbound commit(s) from " + REMOTE + "/" + BRANCH + ": " + git("rev-parse", "--short", "HEAD").stdout.strip())
    return "updated"


def safe_flush():
    try:
        return flush()
    except Exception as exc:  # noqa: BLE001
        alert("auto-sync error: " + repr(exc))
        return "blocked"


def safe_pull():
    try:
        return pull_remote()
    except Exception as exc:  # noqa: BLE001
        alert("inbound sync error: " + repr(exc))
        return "blocked"


def acquire_lock_file(path, wait_seconds=0):
    fh = open(path, "a")
    deadline = time.time() + wait_seconds
    while True:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except OSError:
            if time.time() >= deadline:
                fh.close()
                return None
            time.sleep(1)


def release_lock(fh):
    if fh is not None:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


def run_locked(fn, wait_seconds):
    lock = acquire_lock_file(LOCK_FILE, wait_seconds)
    if lock is None:
        return None
    try:
        return fn()
    finally:
        release_lock(lock)


def main():
    parser = argparse.ArgumentParser(description="Auto-sync watcher for an agent registry.")
    parser.add_argument("--once", action="store_true", help="Run a single outbound sync pass and exit")
    parser.add_argument("--pull", action="store_true", help="Run a single inbound fast-forward pull and exit")
    args = parser.parse_args()

    if not os.path.isdir(os.path.join(REPO, ".git")) and git("rev-parse", "--git-dir").returncode != 0:
        print("error: not a git repository: " + REPO, file=sys.stderr)
        return 2
    os.makedirs(STATE_DIR, exist_ok=True)

    if args.once or args.pull:
        label = "--pull" if args.pull else "--once"
        result = run_locked(safe_pull if args.pull else safe_flush, 120)
        if result is None:
            log("another auto-sync run holds " + LOCK_FILE + "; " + label + " skipped")
            return 1
        log(label + " finished: " + result)
        return 0 if result in ("ok", "clean", "updated", "current", "deferred") else 1

    daemon_lock = acquire_lock_file(DAEMON_LOCK_FILE)
    if daemon_lock is None:
        log("another watcher holds " + DAEMON_LOCK_FILE + "; exiting")
        return 0

    log("watcher started (pid " + str(os.getpid()) + ") for " + REPO)
    log("remote " + REMOTE + "/" + BRANCH + ", require private: " + ("yes" if REQUIRE_PRIVATE else "no")
        + ", skills dir: " + (SKILLS_SRC or "off") + ", inbound pull interval: " + str(PULL_INTERVAL) + "s")
    baseline = snapshot()
    pending_since = None
    last_change = None
    blocked_snap = None
    blocked_at = 0.0
    last_pull = time.time()

    # Catch anything that changed while the watcher was not running.
    if working_tree_dirty():
        pending_since = last_change = time.time()

    while True:
        time.sleep(POLL_SECONDS)
        now_t = time.time()

        if PULL_INTERVAL and now_t - last_pull >= PULL_INTERVAL and pending_since is None:
            last_pull = now_t
            result = run_locked(safe_pull, 0)
            if result == "updated":
                baseline = snapshot()
            continue

        current = snapshot()
        if current != baseline:
            baseline = current
            last_change = now_t
            if pending_since is None:
                pending_since = now_t
                log("change detected; waiting for quiet window")
            continue
        if pending_since is None:
            continue
        if now_t - last_change < DEBOUNCE_SECONDS:
            continue
        if blocked_snap == current and now_t - blocked_at < BLOCKED_RETRY_SECONDS:
            continue
        result = run_locked(safe_flush, 60)
        if result is None:
            continue
        baseline = snapshot()
        if result == "blocked":
            blocked_snap = baseline
            blocked_at = time.time()
            pending_since = last_change = blocked_at
            log("sync blocked; will retry after files change or " + str(BLOCKED_RETRY_SECONDS) + "s")
        else:
            blocked_snap = None
            pending_since = None


if __name__ == "__main__":
    sys.exit(main())
