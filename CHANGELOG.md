# Changelog

All notable changes to this framework are recorded here. Versions follow [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`).

## Versioning rules

- **MAJOR**: breaking changes to the directory layout, the `BOOT.md` schema, or the identity isolation contract. A major release may need manual migration steps, which `UPGRADING.md` describes.
- **MINOR**: backward-compatible additions, such as new starter memories, new global guardrails, new platform adapters, new helper scripts, or new out-of-the-box routines.
- **PATCH**: wording fixes, bug fixes, or non-breaking script improvements.

Every release that changes the framework bumps `VERSION`. `scripts/check_framework_update.py` compares the local `VERSION` with the upstream release and reports the bump type.

## [1.2.0] - 2026-12-29

### Added

- Recipe lookup shared skill in `shared/skills/recipe-lookup/SKILL.md`: read-only lookups over a Markdown recipe library with YAML front matter and a `recipe-index.md`, including gluten-free `unknown` treated as needs-check.
- Pantry Ledger pattern in `shared/skills/pantry-ledger/`: a skill doc, a SemVer-versioned schema doc, and fictional example data for the Items, Log, and Spend tabs. One writer bot, an append-only event log, and read-only access for other bots, with the finance bot limited to Spend.
- Shared skills index entries in `shared/skills/README.md`.
- Unit tests for the new shared skills, their front matter, and private-identifier scrubbing.

## [1.1.0] - 2026-12-27

### Added

- Cross-platform adapter layer: root pointers (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.gemini/settings.json`, `.github/copilot-instructions.md`), `.agents/skills` and `.claude/skills` links, generated `.agents/agents/<slug>.md` definitions, per-platform guides under `adapters/`, and `scripts/generate_adapters.py`.
- SemVer framework versioning with `VERSION` and this changelog.
- Guided upgrade flow in `UPGRADING.md` that walks users through each new release while preserving their own `bots/<slug>/memory.md`, `bots/<slug>/rules.md`, and `shared/user-profile.md` edits.
- Out-of-the-box weekly update-check routine template in `routines/weekly-framework-update-check.md`.
- `scripts/check_framework_update.py` to compare the local version with the upstream release and show the relevant changelog entries.
- No `.docx` guardrail in `shared/global-guardrails.md`: use Markdown or native Google Docs for editable sources and PDF for final submission.
- Self-documenting code guardrail in `shared/global-guardrails.md`: prefer clear code over inline comments, and refactor with tests when a comment seems necessary.
- Unit tests for the update checker and the versioning files.

## [1.0.0] - 2026-12-26

### Added

- Initial public release: `ROSTER.md`, one folder per agent with `BOOT.md`, `rules.md`, `memory.md`, and `references/`, shared guardrails, a profile template, and shared skills.
- Three identity isolation modes (`private`, `public-only`, `separate-candidate`) enforced by `scripts/check_secrets.py` and the `secret-check` CI gate.
- Auto-sync watcher for debounced commits, pushes, and periodic fast-forward pulls.
- Offline unit tests for the registry scripts.
