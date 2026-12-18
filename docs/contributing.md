---
type: Guide
title: Changing the catalog
description: How to add or update rows and relations, where facts may come from, and what to check before a pull request.
---

# Changing the catalog

- Open a pull request. Take every fact from the publisher's own page, never from memory or a search summary, and set `checked` to the day you read it.
- Add the documented `requires` and `supports` relations of each product you add.
- Add a row for every product a project researched, whether it was chosen or not. A row records a product; it does not endorse it.
- No preference goes in here: no default, approved, rejected, ranking or reason.
- Projects pin the catalog: their stack record names the row they use and the commit of this repository it was read at.

Check locally before you push:

```sh
python3 scripts/check.py catalog.tsv   # also checks blocks.tsv and relations.tsv
python3 -m unittest discover -s scripts
```

Format rules: [Catalog format](catalog-format.md) and [Blocks and relations](blocks-and-relations.md).
