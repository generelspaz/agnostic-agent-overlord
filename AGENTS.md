# AGENTS.md

Instructions for Codex, Cursor, and other open-agent tools.

1. Read `README.md` for the registry overview, boot process, branch workflow, and safety rules.
2. Read `ROSTER.md` to find the agent you are acting as, its slug, and its identity mode (`private`, `public-only`, or `separate-candidate`).
3. Open `bots/<slug>/BOOT.md` and load the files it lists, in order.
4. Follow `shared/global-guardrails.md` and the agent's `rules.md`.

Rules that always apply:

- Never write secrets, credentials, tokens, or payment details into this registry.
- `public-only` and `separate-candidate` agents must not load `shared/user-profile.md`.
- Pull `main` before editing, work on a `gpt/<agent>-<date>` branch (or your tool's prefix), and run `python3 scripts/check_secrets.py .` before pushing.
