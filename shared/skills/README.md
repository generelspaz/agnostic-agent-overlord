# Shared skills

Reusable playbooks shared across agents. Each skill lives in its own folder as `shared/skills/<skill-slug>/SKILL.md`. Keep them generic and free of secrets.

If your platform stores user-created skills in a local folder, point `AGENT_SKILLS_DIR` at it (for example `~/.agent-skills`). The auto-sync watcher (`scripts/auto_sync_watcher.py`) then copies changed `<skill-slug>/SKILL.md` files here, replaces em and en dashes with plain punctuation, and commits them only if `scripts/check_secrets.py` passes. Skills that are symlinks are left alone, because the link is already the single source of truth.

## Index

| Skill | Path | Used for |
| --- | --- | --- |
| Example skill | `shared/skills/<skill-slug>/SKILL.md` | Replace this row with your own skills |
