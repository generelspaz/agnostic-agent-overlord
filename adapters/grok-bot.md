# Grok Bot and Grok Build adapter

Thin adapter. Rules and memory stay in the canonical core.

## Grok Build

1. Grok Build reads `AGENTS.md` at the repository root.
2. It discovers shared skills through `.agents/skills/`, which links to `shared/skills/`.
3. Follow `AGENTS.md`: read `ROSTER.md`, then `bots/<slug>/BOOT.md`.

## Grok Bot

1. Grok Bot agents on the same account share one computer, so each agent reads the local registry checkout and opens `bots/<slug>/BOOT.md` directly.
2. Live non-secret config files can be symlinked into `bots/<slug>/references/`, so edits stay in sync with the repository.
3. `scripts/auto_sync_watcher.py` commits and pushes local changes to `main` after a quiet window, but only if `scripts/check_secrets.py` passes, and it pulls remote changes back in.
4. A push listener can pull changes made by other platforms and onboard a matching Grok Bot when a new `bots/<slug>/` folder with a `BOOT.md` lands on `main`.

## Identity isolation

Respect the identity mode in `ROSTER.md` and `bots/<slug>/BOOT.md`. `public-only` and `separate-candidate` agents must not load `shared/user-profile.md`.
