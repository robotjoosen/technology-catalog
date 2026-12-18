# Technology catalog

Facts about the technologies our projects use or consider: which building block each product fills, and where its version line is in its lifecycle. The catalog is neutral. No product here is preferred, allowed or banned. Which product a project uses, and why, is a decision in that project's docs.

## `catalog.tsv`

Tab-separated, one header row, one row per product version line. No tab or line break inside a field. Dates are `YYYY-MM-DD`. An end date the publisher gives only as a month or quarter is recorded as the last day of that month or quarter; a start date given that way stays empty. A value that cannot be confirmed on the publisher's own page stays empty: a date worked out from a policy ("two years after release") is not recorded.

| Column | Content |
| --- | --- |
| `building_block` | The capability, product-neutral: `relational database`, `identity provider`, `job queue` |
| `product` | Product and version line: `PostgreSQL 17` |
| `vendor` | The company or project that publishes it |
| `licence` | SPDX identifier, or `proprietary` |
| `licence_changed` | Date of the last licence change; empty if it never changed |
| `hosting` | Offered as, comma-separated: `saas`, `paas`, `self-hosted` |
| `regions` | Where the vendor runs it, for `saas` and `paas` |
| `status` | `preview`, `supported`, `security-only`, `end-of-life`, `discontinued` |
| `ga_date` | General availability of this version line |
| `support_until` | End of bug fixes |
| `eol_date` | End of security fixes |
| `latest_release` | Latest version and its date |
| `source` | Link to the publisher's lifecycle or release page |
| `checked` | Date the row was last checked against `source` |

### Status

| Status | Fact |
| --- | --- |
| `preview` | Alpha, beta or release candidate; not generally available |
| `supported` | Generally available; gets features and fixes |
| `security-only` | Gets security fixes only |
| `end-of-life` | Gets no fixes |
| `discontinued` | The product itself has stopped: repository archived, service shut down, or project abandoned |

Where the dates are known, the status follows from them: before `ga_date` it is `preview`, until `support_until` `supported`, until `eol_date` `security-only`, after that `end-of-life`. Only `discontinued` is set by hand, with its source.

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

## Changing the catalog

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

## CI

| Workflow | When | What |
| --- | --- | --- |
| `check` | Every push and pull request | Runs the tests and validates all three files; fails on an invalid row, an unknown block or product, or a cycle between blocks |
| `maintenance` | Mondays 06:00 UTC, or by hand | Derives each status from its dates and opens a pull request when one changed. Writes the findings (status that disagrees with its dates, row not checked for over a year, end of life within a year, ended products, a `requires` that no live catalog row meets) to one open issue labelled `maintenance`, and closes it when there are none |

A pull request opened by the `maintenance` workflow does not start the `check` workflow, because GitHub does not run workflows on events caused by its own token. Run `check` by hand on that branch, or close and reopen the pull request, before merging.
