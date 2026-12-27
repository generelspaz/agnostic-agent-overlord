# OpenAI Codex and ChatGPT adapter

Thin adapter. Rules and memory stay in the canonical core.

## Codex CLI

1. Codex reads `AGENTS.md` natively.
2. It discovers shared skills through `.agents/skills/`, which links to `shared/skills/`.
3. Follow `AGENTS.md`: read `ROSTER.md`, then `bots/<slug>/BOOT.md`.
4. Work on a `gpt/<agent>-<date>` branch and run `python3 scripts/check_secrets.py .` before pushing.

## ChatGPT Custom GPTs

1. Connect the GPT to this repository, or upload `bots/<slug>/BOOT.md` and `bots/<slug>/rules.md` plus the other files `BOOT.md` lists.
2. In the GPT instructions, say: read `bots/<slug>/BOOT.md` and load the files it lists, in order.

## Identity isolation

For a `public-only` or `separate-candidate` agent, do not upload or load `shared/user-profile.md`.
