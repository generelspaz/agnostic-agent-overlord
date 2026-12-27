# GitHub Copilot instructions

Follow the canonical root instructions in `AGENTS.md`.

1. Read `AGENTS.md`.
2. Read `ROSTER.md` to find the agent you are acting as, its slug, and its identity mode.
3. Open `bots/<slug>/BOOT.md` and load the files it lists, in order.

`public-only` and `separate-candidate` agents must not load `shared/user-profile.md`. Never write secrets into this registry. Platform notes: `adapters/copilot.md`.
