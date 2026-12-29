# Agnostic Agent Overlord

**A model-agnostic, Git-backed multi-agent registry and memory architecture.** Give every personal and specialist AI agent its own persisted memory, rules, boot file, and references, and boot the same agent from **Grok Bot, Gemini, Claude, ChatGPT/Codex, Meta Muse Code, or GitHub Copilot** without vendor lock-in.

Your agents are only as portable as their context. When memory, rules, and configuration live inside one vendor's product, switching models means starting over, and running two models side by side means two drifting copies of the truth. Agnostic Agent Overlord keeps that context in plain Markdown files (plus JSON configs where an agent needs them) inside a Git repository that every major model can read, so each agent stays the same agent no matter which model is driving it today.

## Why use it

- **No vendor lock-in.** One source of truth, readable by any model or tool that can read a Git repository.
- **One folder per agent.** Each agent owns its `BOOT.md`, `rules.md`, `memory.md`, and `references/`, so specialist agents stay focused and isolated.
- **Identity isolation built in.** Public-persona agents and agents that work for someone else are kept away from your private profile, and CI enforces it.
- **Zero secrets in Git.** A standard-library scanner plus a GitHub Actions gate blocks secrets and identity leaks on every push and pull request.
- **Automatic two-way sync.** Local edits are committed and pushed after a short quiet window, and pushes from other models are pulled back in.
- **Plain files.** No database, no SDK, no runtime. If you can read Markdown, you can audit it.
- **Thin adapter layer.** One canonical `AGENTS.md` plus small per-platform pointers, skill links, and generated agent definitions, so each runtime boots the same agents without duplicated instructions.

## Architecture

```mermaid
flowchart LR
    subgraph Models["Model clients"]
        Grok["Grok Bot"]
        Gemini["Gemini"]
        Claude["Claude<br/>Code and Projects"]
        Codex["ChatGPT / Codex"]
        Muse["Meta Muse Code"]
        Copilot["GitHub Copilot"]
    end

    subgraph Adapters["Adapter layer (thin pointers, no copies)"]
        Canonical["AGENTS.md<br/>canonical root instructions"]
        ClaudePtr["CLAUDE.md<br/>imports @AGENTS.md"]
        GemPtr["GEMINI.md + .gemini/settings.json<br/>imports @AGENTS.md"]
        CopPtr[".github/copilot-instructions.md"]
        SkillLinks[".agents/skills, .claude/skills<br/>link to shared/skills"]
        AgentDefs[".agents/agents/&lt;slug&gt;.md<br/>generated from ROSTER.md"]
    end

    subgraph Registry["Git registry (private recommended)"]
        Roster["ROSTER.md<br/>slug, scope, identity mode"]
        subgraph Agents["bots/&lt;slug&gt;/"]
            Boot["BOOT.md"]
            Rules["rules.md"]
            Memory["memory.md"]
            Refs["references/"]
        end
        Shared["shared/<br/>global-guardrails.md,<br/>user-profile.md (private),<br/>skills/"]
        Gen["scripts/generate_adapters.py<br/>writes agent definitions"]
        Check["scripts/check_secrets.py<br/>secrets + identity isolation"]
    end

    CI["GitHub Actions<br/>secret-check + adapter check + unit tests"]
    Watcher["scripts/auto_sync_watcher.py<br/>debounced commit and push,<br/>periodic fast-forward pull"]

    Grok --> Canonical
    Codex --> Canonical
    Muse --> Canonical
    Muse --> AgentDefs
    Claude --> ClaudePtr
    Gemini --> GemPtr
    Copilot --> CopPtr
    ClaudePtr --> Canonical
    GemPtr --> Canonical
    CopPtr --> Canonical
    Canonical --> Roster
    AgentDefs --> Boot
    SkillLinks -.-> Shared
    Roster --> Gen
    Gen --> AgentDefs
    Roster --> Boot
    Boot --> Rules
    Boot --> Memory
    Boot --> Refs
    Boot --> Shared
    Watcher -- "outbound" --> Registry
    Registry -- "inbound" --> Watcher
    Registry --> CI
    CI --> Check
    CI --> Gen
```

Each model reaches the registry through the adapter layer, which sends it to the canonical `AGENTS.md`, then to `ROSTER.md` and that agent's `BOOT.md`, which lists the files to load and in what order. The sync watcher moves local edits to GitHub and pulls remote edits back. `scripts/check_secrets.py` runs before every automated push, and the GitHub Actions workflow runs it again on every push and pull request.

## Layout

```text
agnostic-agent-overlord/
|-- README.md                          # This file: concepts, boot process, sync, safety
|-- AGENTS.md                          # Canonical root instructions for every agent tool
|-- CLAUDE.md                          # Claude pointer: imports @AGENTS.md
|-- GEMINI.md                          # Gemini pointer: imports @AGENTS.md
|-- ROSTER.md                          # Every agent, its slug, scope, identity mode, status
|-- VERSION                            # Framework version (SemVer)
|-- CHANGELOG.md                       # SemVer release history and versioning rules
|-- UPGRADING.md                       # Guided upgrade playbook for new framework releases
|-- LICENSE                            # MIT
|-- tests/test_registry.py             # Offline unit tests for the scripts
|-- .gitignore
|-- .github/
|   |-- copilot-instructions.md        # Copilot pointer to AGENTS.md, ROSTER.md, BOOT.md
|   `-- workflows/secret-check.yml     # CI gate: secret and identity scan, adapter check, unit tests
|-- .gemini/settings.json              # Tells Gemini CLI to load AGENTS.md and GEMINI.md
|-- .agents/
|   |-- agents/                        # Generated thin definitions, one per agent with a BOOT.md
|   `-- skills -> ../shared/skills     # Skill discovery link
|-- .claude/
|   `-- skills -> ../shared/skills     # Skill discovery link for Claude
|-- adapters/                          # Per-platform adapter guides
|-- scripts/
|   |-- check_secrets.py               # Secret scan + identity isolation check
|   |-- generate_adapters.py           # Generates .agents/agents/<slug>.md from ROSTER.md
|   |-- auto_sync_watcher.py           # Change-triggered auto-push + inbound pull
|   |-- ensure_watcher.sh              # Starts the watcher if it is not running
|   `-- check_framework_update.py      # Compares local VERSION with the upstream release
|-- routines/
|   `-- weekly-framework-update-check.md  # Out-of-the-box weekly update-check routine
|-- shared/
|   |-- user-profile.example.md        # Template for private profile facts
|   |-- global-guardrails.md           # Standing cross-agent rules
|   `-- skills/                        # Shared playbooks (SKILL.md per skill)
|       |-- recipe-lookup/             # Read-only Markdown recipe library lookups
|       `-- pantry-ledger/             # Pantry Ledger skill, schema, and example data
`-- bots/
    |-- _template/                     # Copy this to create a new agent
    |-- overlord/                      # Example orchestrator agent (private)
    |-- research-analyst/              # Example specialist agent (private)
    `-- public-persona-example/        # Example public persona (public-only)
```

Each agent folder contains:

- `BOOT.md`: the entry point. States the agent's identity mode and lists exactly which files to load, in order.
- `rules.md`: the agent's standing behavior and boundaries.
- `memory.md`: durable facts, current state, and key decisions.
- `references/`: configs, symlinked live config files, and links to documents kept elsewhere (for example Google Drive or Notion).

## Core patterns

### 1. One folder per agent

Every agent lives in `bots/<slug>/`. Adding an agent means copying `bots/_template/`, filling in the four files, and adding a row to `ROSTER.md`. Nothing else changes, so agents can be added, retired, or handed to a different model without touching the rest of the registry.

### 2. Root model pointers

Different tools auto-load different files. `AGENTS.md` is the single canonical root instruction file, read natively by Codex, Grok Build, Muse Code, GitHub Copilot, Cursor, and many open-agent tools. `CLAUDE.md` and `GEMINI.md` import it with `@AGENTS.md`, and `.github/copilot-instructions.md` points to it. All of them send the model to `README.md`, `ROSTER.md`, and the right `bots/<slug>/BOOT.md`. The real content lives once, in the agent folders. See the adapter pattern below.

### 3. Three identity isolation modes

| Mode | Who it is for | Profile access |
| --- | --- | --- |
| `private` | Your own personal and specialist agents | May load `shared/user-profile.md` |
| `public-only` | Agents that post or publish under a public persona | Must never load `shared/user-profile.md`; its folder must not contain private identity details |
| `separate-candidate` | Agents that work for someone else, such as a spouse, client, or separate persona | Must not inherit your profile, files, or permissions |

Each agent's mode is declared in `ROSTER.md` and repeated at the top of its `BOOT.md`. `scripts/check_secrets.py` reads `ROSTER.md`, treats every `public-only` and `separate-candidate` folder as isolated, and fails if an isolated folder contains an email address, a LinkedIn profile URL, one of your configured private terms, or an instruction to load the private profile.

### 4. Zero-secrets hygiene and the CI gate

- Credentials, tokens, API keys, cookies, and payment details never go into Git. Keep them in your platform's secret vault or a local secrets manager.
- `scripts/check_secrets.py` scans for common secret patterns and secret-bearing filenames, then runs the identity isolation check.
- `.github/workflows/secret-check.yml` runs the same scan, the adapter drift check, and the unit tests on every push and pull request, so a leak from any model fails CI.

Configure your own private identity terms (they are empty by default):

```bash
# Option A: environment variable (comma-separated)
export AGENT_OVERLORD_PRIVATE_TERMS="Jane Example,Example Corp,Exampletown"

# Option B: local file, one term per line (gitignored)
printf '%s\n' "Jane Example" "Example Corp" > scripts/private_terms.txt

python3 scripts/check_secrets.py .
```

For CI, save the comma-separated list as a repository secret named `AGENT_OVERLORD_PRIVATE_TERMS`. Because it is a secret, the terms never appear in the repository, which matters if your registry is public or ever becomes public.

### 5. Single-source-of-truth config symlinks

When an agent already keeps a live config file on disk (for example a watch list or a schedule), symlink it into `bots/<slug>/references/` instead of copying it:

```bash
ln -s ~/.config/research-analyst/sources.json bots/research-analyst/references/sources.json
```

Edits to the live file show up in the registry automatically, the watcher sees the change through the link, and there is never a stale copy. Only symlink non-secret files, use relative link targets when the file lives inside the registry, and remember that a link to a path outside the repository will dangle on other machines, so note the original location in `references/links.md`.

### 6. Two-way, change-triggered sync

```text
  Grok Bot --+                                   +--> local clone (./agent-registry)
  Gemini ----+--> push --> GitHub registry <-----+
  Claude ----+             (main + CI gate)      +<-- scripts/auto_sync_watcher.py
  Codex -----+                  |                        ^  debounced commit + push
                                +-- webhook / routine ---+  periodic fast-forward pull
```

**Outbound (local edits to GitHub).** `scripts/auto_sync_watcher.py` polls the registry every few seconds. After a change it waits for a quiet window (15 seconds by default) so a multi-file edit becomes one commit. It then:

1. Mirrors changed skills from `AGENT_SKILLS_DIR` into `shared/skills/`, if configured.
2. Confirms the GitHub repository is still private (when `AGENT_REQUIRE_PRIVATE=1`, the default).
3. Runs `scripts/check_secrets.py` and aborts, writing `.sync-alert.log`, if anything trips.
4. Commits, runs `git pull --rebase`, and pushes to the remote branch.
5. If the rebase conflicts, aborts it and pushes the commit to `<model>/auto-sync-<timestamp>` instead. It never force-pushes.

**Inbound (pushes from other models).** The watcher fetches the remote branch every 60 seconds by default and fast-forwards when the remote is ahead and the working tree is clean. For near-instant inbound sync, have a GitHub webhook or a routine triggered by GitHub push events run:

```bash
python3 scripts/auto_sync_watcher.py --pull
```

### 7. Cross-platform adapter pattern

**One canonical core, thin zero-duplication adapters per runtime.** The core is `AGENTS.md`, `ROSTER.md`, `shared/`, and `bots/<slug>/`. Each adapter only maps a runtime's native entry point onto that core. No adapter copies agent rules or memory, so adding a platform never creates a second copy of the truth.

| Platform | Native entry point | Adapter |
| --- | --- | --- |
| Grok Bot and Grok Build | `AGENTS.md`, `.agents/skills/` | `adapters/grok-bot.md` |
| Claude Code and Claude Projects | `CLAUDE.md` imports `@AGENTS.md`, `.claude/skills/` | `adapters/claude.md` |
| Gemini CLI and Gemini Gems | `GEMINI.md` imports `@AGENTS.md`, `.gemini/settings.json` | `adapters/gemini.md` |
| Meta Muse Code | `AGENTS.md`, `.agents/agents/<slug>.md` | `adapters/muse-code.md` |
| OpenAI Codex and ChatGPT | `AGENTS.md`, `.agents/skills/` | `adapters/chatgpt-codex.md` |
| GitHub Copilot | `.github/copilot-instructions.md`, `AGENTS.md` | `adapters/copilot.md` |

- **Skill discovery links.** `.agents/skills` and `.claude/skills` are relative symlinks to `../shared/skills`, so every runtime finds the same skills.
- **Generated agent definitions.** `scripts/generate_adapters.py` reads `ROSTER.md` and writes one thin `.agents/agents/<slug>.md` for each agent that has a `bots/<slug>/BOOT.md`. Definitions point to `BOOT.md`, state the identity mode, and for `public-only` and `separate-candidate` agents explicitly say not to load `shared/user-profile.md`.
- **Drift detection.** `python3 scripts/generate_adapters.py --check` exits 1 when a definition is missing, out of date, or stale. CI runs it on every push and pull request.

Start with [adapters/README.md](adapters/README.md) for the full rationale and per-platform setup.

### 8. Shared skills: recipe lookup and the Pantry Ledger

Shared skills live in `shared/skills/<skill-slug>/` and are discovered through the `.agents/skills` and `.claude/skills` links.

- **Recipe lookup** (`shared/skills/recipe-lookup/SKILL.md`): reads a read-only Markdown recipe library through its `recipe-index.md`, filters on tags, `gluten_free`, and source, opens only matching files, and cites file names. `gluten_free: unknown` is treated as needs-check for anyone with a dietary restriction.
- **Pantry Ledger** (`shared/skills/pantry-ledger/`): an event-driven pattern for tracking food on hand. One writer bot appends events to an append-only Log tab, Items is calculated from the Log, and Spend holds receipt totals for a read-only finance bot. The schema is versioned with SemVer, and the example data is fictional.

## Framework versioning and weekly updates

The framework is versioned with [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`), recorded in `VERSION`. MAJOR covers breaking directory layout, `BOOT.md` schema, or isolation contract changes. MINOR covers new starter memories, global guardrails, platform adapters, helper scripts, and out-of-the-box routines. PATCH covers wording fixes, bug fixes, and non-breaking script improvements.

- `VERSION`: the current framework version (`1.2.0`).
- `CHANGELOG.md`: release history and the versioning rules.
- `UPGRADING.md`: step-by-step playbook for guiding you through a new release, including how new starter memories, guardrails, and adapters are adopted without overwriting your own `bots/<slug>/memory.md`, `bots/<slug>/rules.md`, or `shared/user-profile.md`.
- `scripts/check_framework_update.py`: compares your local `VERSION` with the upstream release. Exit `0` means up to date or ahead, `10` means an update is available, and `2` means an error. Use `--upstream OWNER/REPO`, `--branch`, `--upstream-dir` for offline checks, and `--json` for machine-readable output.
- `routines/weekly-framework-update-check.md`: out-of-the-box weekly routine (cron `0 9 * * 1`, ready for Grok Bot routines, GitHub Actions, or `cron`) that runs the update check, stays quiet when up to date, and walks you through `CHANGELOG.md` and `UPGRADING.md` when a new version is out.

```bash
python3 scripts/check_framework_update.py
```

## Quick start

1. Create your own registry from this template (a **private** repository is strongly recommended, because your registry will hold personal context):

   ```bash
   git clone https://github.com/generelspaz/agnostic-agent-overlord.git ./agent-registry
   cd ./agent-registry
   git remote set-url origin <your-registry-repo-url>
   ```

2. Copy the profile template and fill it in locally:

   ```bash
   cp shared/user-profile.example.md shared/user-profile.md
   ```

   `shared/user-profile.md` is gitignored by default. If your registry is private and you want the profile versioned and available to other models, remove that line from `.gitignore`.

3. Replace the example agents with your own, or copy `bots/_template/` for each new agent, and update `ROSTER.md`.

4. Configure your private identity terms (see above) and run the check:

   ```bash
   python3 scripts/check_secrets.py .
   ```

5. Start the sync watcher:

   ```bash
   bash scripts/ensure_watcher.sh
   ```

## Booting an agent

1. Open the registry and read `ROSTER.md` to find the agent's slug and identity mode.
2. Open `bots/<slug>/BOOT.md` and read the files it lists, in the order it lists them.
3. Follow the agent's `rules.md` for the rest of the session.
4. Before editing, pull the latest `main`.

### Grok Bot

Point the agent at its folder (for example `bots/research-analyst/`) and have it read `BOOT.md` first. If the platform keeps its own internal memory, treat this registry as the portable copy that other models read.

### Gemini

Connect Gemini to GitHub (or upload the registry files) and tell it: "Read `bots/<slug>/BOOT.md` in my agent registry and follow it."

### ChatGPT / Codex

Codex and other tools that read `AGENTS.md` automatically find the root pointer, which sends them to this README, `ROSTER.md`, and `bots/<slug>/BOOT.md`. In ChatGPT, attach or connect the repository and name the agent.

### Claude

Claude Code reads `CLAUDE.md` automatically. For Claude Projects, add the registry files to the project and start with `bots/<slug>/BOOT.md`.

## Watcher configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `AGENT_REPO_DIR` | The repository containing the script | Registry clone to watch |
| `AGENT_SKILLS_DIR` | Unset (off) | External skills folder, for example `~/.agent-skills`, mirrored into `shared/skills/` |
| `AGENT_REMOTE` | `origin` | Git remote name |
| `AGENT_BRANCH` | `main` | Branch to sync |
| `AGENT_REQUIRE_PRIVATE` | `1` | Block pushes unless the GitHub repo is confirmed private (needs the GitHub CLI). Set `0` only for an intentionally public, fully scrubbed registry |
| `AGENT_MODEL` | `agent` | Prefix for fallback branches, for example `grok`, `gemini`, `claude`, `gpt` |
| `AGENT_POLL_SECONDS` | `3` | Local change poll interval |
| `AGENT_DEBOUNCE_SECONDS` | `15` | Quiet window after the last change |
| `AGENT_PULL_INTERVAL` | `60` | Seconds between inbound remote checks (`0` disables) |
| `AGENT_STATE_DIR` | System temp dir | Lock, PID, and log files |

Commits use your own `git config` identity. Useful commands:

```bash
bash scripts/ensure_watcher.sh                 # start if not running
python3 scripts/auto_sync_watcher.py --once    # one outbound sync pass
python3 scripts/auto_sync_watcher.py --pull    # one inbound fast-forward pull
```

## Branch-per-session workflow

- Pull `main` before editing.
- Work on a branch named for the model, agent, and date:
  - `grok/<agent>-<date>`
  - `gemini/<agent>-<date>`
  - `claude/<agent>-<date>`
  - `gpt/<agent>-<date>`
- Commit at real milestones (rule changes, config updates, periodic reviews), not after every tiny edit, so token overhead stays near zero.
- Merge through a pull request so two models never overwrite each other silently.
- Run `python3 scripts/check_secrets.py .` before every push.

Because the watcher pushes straight to `main`, keep using session branches for larger changes when you want a pull request review.

## Where things live

**Read in your docs app, run in Git, share only what is scrubbed.**

- **Documents (Google Drive, Notion, and similar):** anything read, edited by hand, or opened on a phone. Agents link to these from `references/links.md`.
- **Your registry (private Git):** rules, memory, configs, and scripts that benefit from version control and should stay private.
- **Public repositories:** only scrubbed, generic code, guardrails, CI, and templates.

## Secrets

Never commit passwords, API keys, tokens, cookies, payment card numbers, government ID numbers, or vault secrets. `.gitignore` excludes common secret files, and the `secret-check` workflow scans every push and pull request.

## Publishing a scrubbed copy

If you want to share a rule, skill, or workflow publicly, publish a scrubbed, generic copy to a separate public repository. Remove personal, employer, client, and account-specific details first, and run the secret check on the copy.

## Tests

The scripts have offline unit tests that use only the Python 3 standard library. They cover secret detection, placeholder handling, secret filenames, identity isolation, private-term matching, watcher helpers, the adapter generator, the skill symlinks, and the root adapter pointers. Run them from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome. Keep examples generic, keep scripts standard-library only, and avoid em dashes and en dashes in documentation.

## License

[MIT](LICENSE)
