# Memory: Overlord

## Purpose

- This registry keeps agent context, memory, rules, and references in Git, with one directory per agent, so Grok Bot, Gemini, ChatGPT/Codex, and Claude can all work from the same source of truth.

## Status

- Example agent. Replace this file with your own registry's history and decisions.

## Decisions

- Read in your docs app, run in Git, share only what is scrubbed.
- Branch per session, commit at milestones, to keep token overhead near zero.
- Identity modes: `private`, `public-only`, `separate-candidate`.
