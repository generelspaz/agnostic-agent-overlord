# Claude adapter

Thin adapter. Rules and memory stay in the canonical core.

## Claude Code

1. Claude Code reads `CLAUDE.md`, which imports `@AGENTS.md`.
2. It discovers shared skills through `.claude/skills/`, which links to `shared/skills/`.
3. Follow `AGENTS.md`: read `ROSTER.md`, then `bots/<slug>/BOOT.md`, and load the files it lists.
4. Work on a `claude/<agent>-<date>` branch and run `python3 scripts/check_secrets.py .` before pushing.

## Claude Projects

1. Attach `AGENTS.md`, `ROSTER.md`, and the chosen `bots/<slug>/BOOT.md` to the project knowledge.
2. Attach the files that `BOOT.md` lists, unless the project can read the repository directly.
3. Start the session by naming the agent so the project follows that agent's `BOOT.md`.

## Identity isolation

For a `public-only` or `separate-candidate` agent, do not attach `shared/user-profile.md`.
