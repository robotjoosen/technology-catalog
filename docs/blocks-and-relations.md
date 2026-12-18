---
type: Reference
title: Blocks and relations
description: How blocks.tsv orders building blocks and how relations.tsv records documented compatibility between products.
---

# Blocks and relations

## `blocks.tsv`

The building blocks and which other blocks each one depends on, product-neutral. It sets the order of decisions when a stack is built: a block is decided after the blocks it depends on. Every `building_block` in `catalog.tsv` must be listed here.

| Column | Content |
| --- | --- |
| `building_block` | The block's name, as `catalog.tsv` uses it |
| `depends_on` | Blocks that must be decided first, comma-separated; empty if none |

A dependency is structural, not a preference: an ORM depends on a language and a relational database because it cannot be chosen without them.

## `relations.tsv`

Compatibility between products, only as the publisher documents it. A combination with no row is unknown, not incompatible.

| Column | Content |
| --- | --- |
| `from` | A `product` in `catalog.tsv`, exactly: `Symfony 7.4` |
| `relation` | `requires` (cannot run without it), `supports` (documented to work with it), `replaces` (named by the publisher as its successor) |
| `to` | A product name without version, matching every version line of it in `catalog.tsv`: `PHP` |
| `constraint` | Versions of `to`: comma means and, `|` means or: `>=8.2`, `>=8.2, <9`, `>=20.19, <21 | >=22.12`; empty for any version. A version line meets it at its own precision: `Node.js 22` meets `>=22.12` |
| `source` | Link to the page that documents the relation |
| `checked` | Date the relation was last checked against `source` |

The check script rejects a block that depends on an unknown block, a cycle between blocks, a relation whose `from` or `to` is not in the catalog, and a malformed constraint. See [Maintenance](maintenance.md) for the findings relations produce.
