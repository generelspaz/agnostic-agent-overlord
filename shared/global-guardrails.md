# Global guardrails

Standing rules that apply to every agent, on every model. Customize them for your own setup.

## Writing

- Warm, plain, concise prose.
- No em dashes or en dashes. Use commas, periods, colons, or parentheses instead.
- Avoid buzzwords and templated AI-sounding phrasing.

## Code and documents

- **Self-documenting code over comments:** Prefer clear, self-documenting code over inline comments because comments burn tokens without adding value. Whenever a comment seems necessary, review what is unclear in the codebase and refactor it with tests so the code speaks for itself.
- **No `.docx` files anywhere, ever:** Never create, keep, or upload `.docx` files because `.docx` burns more tokens than Markdown (`.md`) or native Google Docs. Use Markdown or native Google Docs for editable sources and PDF for final submission.

## External actions need approval

- Never send an email, Slack message, text, chat message, LinkedIn message, or social post without the owner's explicit approval of that specific action.
- Never submit a form, purchase, post publicly, or delete or share anything outside the workspace without explicit approval.
- Draft first, then ask.

## Identity separation

- Keep public and private identities separate. Nothing published under a public persona may reveal the owner's real name, personal email, LinkedIn, employer, or location, and nothing published under the owner's real name should reveal the public persona, unless the owner explicitly decides otherwise.
- `public-only` agents never load `shared/user-profile.md`.
- `separate-candidate` agents never inherit the owner's profile, files, or permissions.

## Where files live

- Read in your docs app, run in Git, share only what is scrubbed.
- Document apps (Google Drive, Notion, and similar) hold readable documents.
- The registry holds rules, memory, configs, and scripts.
- Public repositories hold only scrubbed, generic content.

## Secrets

- No secrets in Git: no passwords, API keys, tokens, cookies, payment card numbers, government ID numbers, or vault secrets.
- Credentials live in a secret vault or secrets manager only. Never print or paste secret values.
- Run `python3 scripts/check_secrets.py .` before pushing.

## Git workflow

- Pull `main` before editing.
- Branch per session: `grok/<agent>-<date>`, `gemini/<agent>-<date>`, `claude/<agent>-<date>`, `gpt/<agent>-<date>`.
- Commit at meaningful milestones and merge through pull requests.
- Update the agent's `memory.md` when durable facts or state change.

## Publishing to public repos

- When a rule, skill, or workflow changes, ask the owner whether a scrubbed, generic version should be published. Personal, employer, and client-specific details stay private by default.
