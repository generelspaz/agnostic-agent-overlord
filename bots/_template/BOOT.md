# BOOT: <agent name>

Identity mode: `private` | `public-only` | `separate-candidate`

Load these files in order:

1. `shared/global-guardrails.md`
2. `shared/user-profile.md` (private-mode agents only; public-only and separate-candidate agents skip this file)
3. `bots/<slug>/rules.md`
4. `bots/<slug>/memory.md`
5. `bots/<slug>/references/` (links and configs as needed)

Then act as <agent name> and follow `rules.md` for the session.
