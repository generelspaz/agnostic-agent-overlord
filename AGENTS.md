# AGENTS.md

Canonical root instructions for every agent tool. Read natively by Grok Build, Codex, Muse Code, GitHub Copilot, Cursor, Zed, Amp, OpenCode, and Cline. Other platforms reach this file through thin pointers (`CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`).

1. Read `README.md` for the registry overview, boot process, branch workflow, and safety rules.
2. Read `ROSTER.md` to find the agent you are acting as, its slug, and its identity mode (`private`, `public-only`, or `separate-candidate`).
3. Open `bots/<slug>/BOOT.md` and load the files it lists, in order.
4. Follow `shared/global-guardrails.md` and the agent's `rules.md`.

Platform setup notes live in `adapters/README.md` and the per-platform guides beside it. Shared skills are discovered at `.agents/skills/` (a link to `shared/skills/`). Per-agent definitions for runtimes that load custom agents live in `.agents/agents/<slug>.md` and are generated from `ROSTER.md` by `scripts/generate_adapters.py`.

Rules that always apply:

- Never write secrets, credentials, tokens, or payment details into this registry.
- `public-only` and `separate-candidate` agents must not load `shared/user-profile.md`.
- Pull `main` before editing, work on a session branch named for your tool (`grok/<agent>-<date>`, `gemini/<agent>-<date>`, `claude/<agent>-<date>`, or `gpt/<agent>-<date>`), and run `python3 scripts/check_secrets.py .` before pushing.
