# Routine: weekly framework update check

Out-of-the-box routine that checks once a week whether a newer framework release is available, and guides the user through the upgrade when there is one.

## Schedule

- Cron: `0 9 * * 1` (every Monday at 9:00 AM, local time)
- Runs on: Grok Bot routines, GitHub Actions (`schedule`), or system `cron`

## Instructions for the assistant

1. Pull the latest `main` of the registry with `git pull --ff-only origin main`.
2. Run `python3 scripts/check_framework_update.py`.
3. Act on the exit code:
   - `0`: up to date or ahead. Stay quiet and send nothing.
   - `10`: an update is available. Tell the user the local version, the new version, and the bump type, summarize the changelog entries the script printed, and offer to walk them through `UPGRADING.md`. Do not change any files until the user agrees.
   - `2`: the check failed. Report the error once, briefly, and do not retry in a loop.
4. If the user agrees to upgrade, follow `UPGRADING.md` step by step and preserve all custom `bots/<slug>/memory.md`, `bots/<slug>/rules.md`, and `shared/user-profile.md` edits.

## GitHub Actions example

```yaml
name: weekly-framework-update-check

on:
  schedule:
    - cron: "0 9 * * 1"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python3 scripts/check_framework_update.py
        continue-on-error: true
```

## cron example

```bash
0 9 * * 1 cd /path/to/registry && git pull --ff-only origin main && python3 scripts/check_framework_update.py
```
