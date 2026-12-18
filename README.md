# Technology catalog

Facts about technologies: which building block each product fills, where its version line is in its lifecycle, which blocks depend on which, and which products are documented to work together. The catalog is neutral: no product is preferred, allowed or banned. Which product a project uses, and why, is a decision in that project's docs.

Every fact comes from the publisher's own page, with a link and the date it was checked. A weekly job updates statuses from their dates and reports what is ending.

## Files

| File | Holds |
| --- | --- |
| `catalog.tsv` | One row per product version line: block, vendor, licence, status, dates, latest release, source |
| `blocks.tsv` | The building blocks and the blocks each depends on |
| `relations.tsv` | Documented compatibility: `requires`, `supports`, `replaces`, with a version constraint |
| `scripts/check.py` | Validates the three files, derives statuses, writes the findings report |

## Quick start

```sh
grep -i postgres catalog.tsv                                     # rows for a product
awk -F'\t' '$1=="web framework" {print $2, $8, $11}' catalog.tsv  # a block's products, status, end of life
awk -F'\t' '$1=="Symfony 7.4"' relations.tsv                      # what a product requires
python3 scripts/check.py catalog.tsv --report report.md           # validate and list findings
```

## Docs

The docs are an [OKF](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md) bundle in [`docs/`](docs/index.md):

- [Catalog format](docs/catalog-format.md): columns, statuses, date rules.
- [Blocks and relations](docs/blocks-and-relations.md): block order and compatibility.
- [Querying the catalog](docs/querying.md): grep and awk recipes.
- [Changing the catalog](docs/contributing.md): adding rows and relations by pull request.
- [Maintenance](docs/maintenance.md): the CI workflows and their findings.

## Licence

No licence has been chosen yet.
