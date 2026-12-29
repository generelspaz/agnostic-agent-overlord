# Upgrading the framework

This playbook shows how an assistant guides the user through applying a new SemVer release of the framework without losing local work. The framework ships shared files (guardrails, templates, adapters, scripts, routines). You control the content inside `bots/<slug>/` and `shared/user-profile.md`. An upgrade updates the framework and never overwrites that content.

## Files an upgrade must preserve

- `bots/<slug>/memory.md`: every agent's accumulated memory.
- `bots/<slug>/rules.md`: every agent's custom rules.
- `bots/<slug>/references/`: configs, symlinks, and links.
- `shared/user-profile.md`: private profile facts.
- `ROSTER.md` rows for agents added locally.
- Any local edits to `shared/global-guardrails.md`, which are merged rather than replaced.

## Files an upgrade may update

- `VERSION`, `CHANGELOG.md`, `UPGRADING.md`
- `bots/_template/` (starter files for new agents only)
- `adapters/`, root pointers (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `.gemini/settings.json`), and `.agents/agents/`
- `scripts/`, `routines/`, `.github/workflows/`, and `tests/`
- New sections of `shared/global-guardrails.md`
- `shared/skills/` (shared skills and patterns; keep any skills you added locally)

## Step-by-step guided upgrade

1. **Check for an update.** Run `python3 scripts/check_framework_update.py`. Exit code `0` means up to date or ahead, so stop and say nothing more is needed. Exit code `10` means an update is available; the output shows the local version, the upstream version, the bump type (`patch`, `minor`, or `major`), and the changelog entries between them. Exit code `2` means the check failed (network or invalid version); report the error and stop.

2. **Explain what changed.** Summarize the printed changelog entries in plain language, grouped by the bump type:
   - `patch`: small fixes. Usually safe to apply directly.
   - `minor`: new features such as starter memories, guardrails, adapters, scripts, or routines. Walk through each addition one at a time.
   - `major`: breaking layout, `BOOT.md` schema, or isolation contract changes. Read the migration notes for that release in this file before changing anything, and get the user's confirmation first.

3. **Save a restore point.** Make sure the working tree is committed, then create a branch for the upgrade:

   ```bash
   git status --short
   git pull --ff-only origin main
   git checkout -b upgrade/framework-<new-version>
   ```

4. **Fetch the new release without merging it.** Add the upstream template as a remote once, then fetch it:

   ```bash
   git remote add upstream https://github.com/generelspaz/agnostic-agent-overlord.git 2>/dev/null || true
   git fetch upstream main
   git diff --stat HEAD upstream/main
   ```

   If the registry is a plain clone rather than a Git fork, or upstream history is unrelated, copy the upstream files into a temporary folder instead and compare with `diff -ru`.

5. **Review each changed framework file with the user.** For every file in the diff:
   - Framework file that was never customized locally: take the upstream version.
   - Framework file customized locally (for example `shared/global-guardrails.md`): merge the new upstream lines into the local file and keep the local edits.
   - `bots/_template/`: update the template for future agents. Do not copy template changes over existing `bots/<slug>/` folders automatically.
   - Existing `bots/<slug>/memory.md`, `bots/<slug>/rules.md`, `references/`, `shared/user-profile.md`, and `ROSTER.md`: keep the local version.

   ```bash
   git checkout upstream/main -- VERSION CHANGELOG.md UPGRADING.md adapters scripts routines
   ```

   Adjust that list to the files reviewed in this step.

6. **Adopt new starter memories.** When a release adds starter content to `bots/_template/memory.md` or a new starter file:
   - Show the user the new starter entries.
   - Ask which existing agents should receive them.
   - For each chosen agent, append only the new entries to `bots/<slug>/memory.md` under a dated heading. Never replace or reorder existing entries.
   - Skip any entry the agent already has, and skip any entry that conflicts with that agent's identity mode (for example, private profile facts never go into a `public-only` or `separate-candidate` agent).

7. **Adopt new guardrails, adapters, and routines.**
   - New global guardrails: append them to `shared/global-guardrails.md` if they are not already present.
   - New adapters: add the new files, then run `python3 scripts/generate_adapters.py` and `python3 scripts/generate_adapters.py --check`.
   - New routines: offer to set up the routine from its template in `routines/`. Creating or changing a routine needs the user's approval.

8. **Verify.**

   ```bash
   cat VERSION
   python3 scripts/check_secrets.py .
   python3 scripts/generate_adapters.py --check
   python3 scripts/check_framework_update.py
   git diff main --stat -- 'bots/*/memory.md' 'bots/*/rules.md' shared/user-profile.md
   ```

   `VERSION` should match the new release, the checks should pass, the update check should report up to date, and the last diff should show only the starter entries the user chose to add.

9. **Commit and finish.** Commit on the upgrade branch, then merge into `main` through a pull request (or directly when the user prefers). Summarize what was updated, what was preserved, and any follow-ups.

   ```bash
   git add -A
   git commit -m "Upgrade framework to <new-version>"
   ```

If anything looks wrong, `git checkout main` and delete the upgrade branch to return to the restore point.

## Example: upgrading from 1.1.0 to 1.2.0

1. `python3 scripts/check_framework_update.py` exits `10` and reports local `1.1.0`, upstream `1.2.0`, a `minor` update, and the `1.2.0` changelog entry.
2. The assistant explains that `1.2.0` adds the recipe lookup shared skill and the Pantry Ledger pattern under `shared/skills/`.
3. The assistant creates `upgrade/framework-1.2.0` and fetches `upstream/main`.
4. The assistant takes the upstream versions of `VERSION`, `CHANGELOG.md`, `UPGRADING.md`, and `tests/`, and adds `shared/skills/recipe-lookup/` and `shared/skills/pantry-ledger/`.
5. The assistant merges the new index rows into `shared/skills/README.md` and keeps any skills added locally.
6. `1.2.0` adds no new starter memories, so no `bots/<slug>/memory.md` changes.
7. The assistant runs the verification commands. `VERSION` reads `1.2.0`, and every `bots/<slug>/memory.md` and `rules.md` is unchanged.
8. The assistant commits `Upgrade framework to 1.2.0` and merges.

## Example: upgrading from 1.0.0 to 1.1.0

1. `python3 scripts/check_framework_update.py` exits `10` and reports local `1.0.0`, upstream `1.1.0`, a `minor` update, and the `1.1.0` changelog entry.
2. The assistant explains that `1.1.0` adds the cross-platform adapter layer, SemVer versioning, this upgrade playbook, the weekly update-check routine, and the no `.docx` and self-documenting code guardrails.
3. The assistant creates `upgrade/framework-1.1.0` and fetches `upstream/main`.
4. The assistant takes the upstream versions of `VERSION`, `CHANGELOG.md`, `UPGRADING.md`, `adapters/`, the root pointers, `.agents/`, `.claude/`, `.gemini/`, `scripts/generate_adapters.py`, `scripts/check_framework_update.py`, and `routines/`.
5. The assistant merges the two new guardrail bullets into `shared/global-guardrails.md` and keeps any local guardrail edits.
6. `1.1.0` adds no new starter memories, so no `bots/<slug>/memory.md` changes. If it had, the assistant would ask which agents should receive them and append only those entries.
7. The assistant runs `python3 scripts/generate_adapters.py`, then the verification commands. `VERSION` reads `1.1.0`, and every `bots/<slug>/memory.md` and `rules.md` is unchanged.
8. The assistant commits `Upgrade framework to 1.1.0`, merges, and offers to set up the weekly update-check routine from `routines/weekly-framework-update-check.md`.
