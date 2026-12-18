---
type: Guide
title: Querying the catalog
description: Find products, defaults by status, end-of-life dates and compatible combinations with grep and awk.
---

# Querying the catalog

The files are tab-separated with one header row, so `grep` finds a product and `awk -F'\t'` filters a column. Column numbers in `catalog.tsv`: 1 `building_block`, 2 `product`, 4 `licence`, 8 `status`, 11 `eol_date`, 13 `source`.

```sh
# Every row for a product
grep -i postgres catalog.tsv

# Every product for a building block, with its status and end of life
awk -F'\t' '$1=="relational database" {print $2, $8, $11}' catalog.tsv

# Products that reach end of life before a date (ISO dates sort as text)
awk -F'\t' 'NR>1 && $11!="" && $11<"2027-12-31" {print $11, $2}' catalog.tsv | sort

# Products that only get security fixes
awk -F'\t' '$8=="security-only" {print $1": "$2}' catalog.tsv

# What a product requires or supports
awk -F'\t' '$1=="Symfony 7.4"' relations.tsv

# Which frameworks require a language
awk -F'\t' '$2=="requires" && $3=="PHP" {print $1, $4}' relations.tsv

# The order in which building blocks are decided
cat blocks.tsv
```

The status, dates and relations are facts. Choosing between products is a project decision; see [Catalog format](catalog-format.md).
