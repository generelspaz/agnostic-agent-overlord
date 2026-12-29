---
name: recipe-lookup
description: Use when an agent needs to find, suggest, or read a recipe from a read-only Markdown recipe library, filtered by dish, ingredient, meal type, tag, source, or dietary need.
---

# Recipe lookup

A recipe library is a read-only set of Markdown files kept in a document store such as Google Drive: one `.md` file per recipe, plus `recipe-index.md`.

Each recipe file starts with YAML front matter, followed by Ingredients, Instructions, and Notes sections:

```yaml
---
title: Example Vegetable Soup
source: example-collection
tags: [dinner, soup, vegetarian]
servings: 4
times:
  prep: 15 minutes
  cook: 30 minutes
gluten_free: unknown
---
```

- `title`: the recipe name.
- `source`: the collection or book the recipe came from, optionally with a page number.
- `tags`: meal type (breakfast, dinner, dessert), protein, and method (sheet-pan, slow-cooker, air-fryer).
- `servings`: how many servings the recipe makes.
- `times`: prep and cook times.
- `gluten_free`: `true`, `false`, or `unknown`.

`recipe-index.md` lists every recipe with its title, file name, source, tags, and gluten-free flag.

## Steps

1. Read `recipe-index.md` first.
2. Filter the index on the request: a title or keyword match, `tags`, `gluten_free`, or `source`.
3. Open only the matching recipe files. Do not read the whole library.
4. For ingredient questions ("what can I make with X"), shortlist from the index tags first, then confirm in the Ingredients section of each candidate.
5. Answer with the recipe title and cite its file name, plus the source page when the file gives one.

## Rules

- Treat `gluten_free: false` as not safe for anyone with a dietary restriction such as celiac disease.
- Treat `gluten_free: unknown` as needs-check. Say so when suggesting the recipe, and point out ingredients that often contain gluten, such as soy sauce, oats, packaged seasonings, flour, bread, and cake mix.
- Keep blank quantities and illegible marks as written. Never invent a missing amount; point to the file's Notes instead.
- Never edit, rename, move, or delete library files. One owner bot owns the library, including its recipe documents and index. Other bots send corrections and new recipes to that owner.
- If the library cannot be reached, say so and stop. Do not guess recipe contents from memory.

## Related

The [Pantry Ledger](../pantry-ledger/SKILL.md) uses this library's ingredient vocabulary to normalize grocery item names, and subtracts a recipe's ingredient amounts when a meal is marked cooked.
