---
type: Reference
title: Catalog format
description: The columns of catalog.tsv, the lifecycle statuses, and how dates are recorded.
---

# Catalog format

The catalog records facts, not preferences. No product is preferred, allowed or banned here; which product a project uses, and why, is a decision in that project's docs.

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

## Status

| Status | Fact |
| --- | --- |
| `preview` | Alpha, beta or release candidate; not generally available |
| `supported` | Generally available; gets features and fixes |
| `security-only` | Gets security fixes only |
| `end-of-life` | Gets no fixes |
| `discontinued` | The product itself has stopped: repository archived, service shut down, or project abandoned |

Where the dates are known, the status follows from them: before `ga_date` it is `preview`, until `support_until` `supported`, until `eol_date` `security-only`, after that `end-of-life`. Only `discontinued` is set by hand, with its source.

See [Blocks and relations](blocks-and-relations.md) for the two files that link rows together.
