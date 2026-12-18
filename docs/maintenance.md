---
type: Reference
title: Maintenance
description: What the check and maintenance workflows do, which findings they report, and their known limits.
---

# Maintenance

| Workflow | When | What |
| --- | --- | --- |
| `check` | Every push and pull request | Runs the tests and validates all three files; fails on an invalid row, an unknown block or product, or a cycle between blocks |
| `maintenance` | Mondays 06:00 UTC, or by hand | Derives each status from its dates and opens a pull request when one changed. Writes the findings (status that disagrees with its dates, row not checked for over a year, end of life within a year, ended products, a `requires` that no live catalog row meets) to one open issue labelled `maintenance`, and closes it when there are none |

A pull request opened by the `maintenance` workflow does not start the `check` workflow, because GitHub does not run workflows on events caused by its own token. Run `check` by hand on that branch, or close and reopen the pull request, before merging.

## Findings

| Finding | When |
| --- | --- |
| Status disagrees with its dates | A `ga_date`, `support_until` or `eol_date` has passed and the status was not updated |
| Not checked for over a year | A row or relation's `checked` is more than 365 days old |
| End of life within a year | `eol_date` falls in the next 365 days |
| End of life or discontinued | Status is `end-of-life` or `discontinued` |
| Requirement not met | A `requires` relation that no catalog row meets, or only rows that have ended |

## Limits

- A row without dates keeps the status it was given; the maintenance run cannot update it. Go, Rust, React and other products without published end dates need a manual check.
- Run the same checks locally with `python3 scripts/check.py catalog.tsv --report report.md`.
