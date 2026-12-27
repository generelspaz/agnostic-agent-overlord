# Gemini adapter

Thin adapter. Rules and memory stay in the canonical core.

## Gemini CLI

1. `.gemini/settings.json` sets `context.fileName` to `AGENTS.md` and `GEMINI.md`, so Gemini CLI loads both.
2. `GEMINI.md` imports `@AGENTS.md`.
3. Shared skills are discovered through `.agents/skills/`, which links to `shared/skills/`.
4. Follow `AGENTS.md`: read `ROSTER.md`, then `bots/<slug>/BOOT.md`.
5. Work on a `gemini/<agent>-<date>` branch and run `python3 scripts/check_secrets.py .` before pushing.

## Gemini Gems

1. Connect the Gem to this GitHub repository, or attach `bots/<slug>/BOOT.md` and the files it lists.
2. In the Gem instructions, say: read `ROSTER.md`, then `bots/<slug>/BOOT.md`, and follow it.

## Identity isolation

For a `public-only` or `separate-candidate` agent, do not attach or load `shared/user-profile.md`.
