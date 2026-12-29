# Shared skills

Reusable playbooks shared across agents. Each skill lives in its own folder as `shared/skills/<skill-slug>/SKILL.md`. Keep them generic and free of secrets.

If your platform stores user-created skills in a local folder, point `AGENT_SKILLS_DIR` at it (for example `~/.agent-skills`). The auto-sync watcher (`scripts/auto_sync_watcher.py`) then copies changed `<skill-slug>/SKILL.md` files here, replaces em and en dashes with plain punctuation, and commits them only if `scripts/check_secrets.py` passes. Skills that are symlinks are left alone, because the link is already the single source of truth.

## Index

| Skill | Path | Used for |
| --- | --- | --- |
| Recipe lookup | `shared/skills/recipe-lookup/SKILL.md` | Finding and reading recipes in a read-only Markdown recipe library |
| Pantry Ledger | `shared/skills/pantry-ledger/SKILL.md` | Event-driven food-on-hand tracking with one writer, an append-only log, and read-only finance access |
