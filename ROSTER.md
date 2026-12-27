# Agent roster

Identity modes:

- `private`: may load `shared/user-profile.md`.
- `public-only`: operates only under a public persona and must never load `shared/user-profile.md`.
- `separate-candidate`: works for a different person (a spouse, client, or separate persona) and must not inherit the owner's profile, files, or permissions.

`scripts/check_secrets.py` reads the identity mode column of this table and treats every `public-only` and `separate-candidate` folder as isolated.

Status: **Example** marks a template agent you can replace. Use **Synced** once an agent's folder is up to date.

| Agent | Slug | Scope | Identity mode | Status |
| --- | --- | --- | --- | --- |
| Overlord | `overlord` | Owns this registry, onboards agents, keeps the roster in sync, coordinates cross-model work | `private` | Example |
| Research Analyst | `research-analyst` | Researches topics, compares sources, and writes short briefs | `private` | Example |
| Public Persona Example | `public-persona-example` | Posts and publishes under a public persona only | `public-only` | Example |
| Client Assistant Example | `client-assistant-example` | Works for a separate person; create its folder from `bots/_template/` when needed | `separate-candidate` | Example |

Template for new agents: `bots/_template/`.
