# References: Research Analyst

- Add links to reading lists, saved documents, or trackers here.

## Single-source-of-truth config symlink (example)

If this agent keeps a live config file on disk, symlink it here instead of copying it:

```bash
ln -s ~/.config/research-analyst/sources.json bots/research-analyst/references/sources.json
```

- `references/sources.json`: example live source list (symlink target: `~/.config/research-analyst/sources.json`)
