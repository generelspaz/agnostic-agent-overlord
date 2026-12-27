# Meta Muse Code adapter

Thin adapter. Rules and memory stay in the canonical core.

## Setup

1. Muse Code reads `AGENTS.md` natively. Follow it: read `ROSTER.md`, then `bots/<slug>/BOOT.md`.
2. Muse Code loads custom agent definitions from `.agents/agents/<slug>.md`.
3. Each definition has YAML frontmatter with `name` and `description`, and a short body that tells the runtime to read `bots/<slug>/BOOT.md` and follow its identity isolation mode.
4. Shared skills are discovered through `.agents/skills/`, which links to `shared/skills/`.

## Regenerating definitions

```bash
python3 scripts/generate_adapters.py
```

The generator reads `ROSTER.md` and writes one `.agents/agents/<slug>.md` per agent that has a `bots/<slug>/BOOT.md`. Definitions never copy `rules.md` or `memory.md`.

## Identity isolation

Definitions for `public-only` and `separate-candidate` agents explicitly forbid loading `shared/user-profile.md`.
