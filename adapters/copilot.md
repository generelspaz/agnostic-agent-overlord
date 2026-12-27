# GitHub Copilot adapter

Thin adapter. Rules and memory stay in the canonical core.

## Setup

1. Copilot reads `.github/copilot-instructions.md`, which points to `AGENTS.md`, `ROSTER.md`, and `bots/<slug>/BOOT.md`.
2. Copilot also reads `AGENTS.md` natively.
3. Shared skills are discovered through `.agents/skills/`, which links to `shared/skills/`.
4. Follow `AGENTS.md`: read `ROSTER.md`, then `bots/<slug>/BOOT.md`, and load the files it lists.
5. Run `python3 scripts/check_secrets.py .` before pushing.

## Identity isolation

`public-only` and `separate-candidate` agents must not load `shared/user-profile.md`.
