"""Check catalog.tsv: validate rows, derive lifecycle status from dates, report maintenance findings.

Usage:
  python3 scripts/check.py catalog.tsv                 validate; exit 1 on invalid rows
  python3 scripts/check.py catalog.tsv --fix           also rewrite status where the dates say otherwise
  python3 scripts/check.py catalog.tsv --report FILE   also write the maintenance findings as markdown
  --today YYYY-MM-DD overrides the date (for tests).
"""
import argparse
import datetime as dt
import sys

COLUMNS = [
    "building_block", "product", "vendor", "licence", "licence_changed", "hosting", "regions", "status",
    "ga_date", "support_until", "eol_date", "latest_release", "source", "checked",
]
STATUSES = {"preview", "supported", "security-only", "end-of-life", "discontinued"}
HOSTING = {"saas", "paas", "self-hosted"}
DATES = ["licence_changed", "ga_date", "support_until", "eol_date", "checked"]
STALE_DAYS = 365
EOL_WARN_DAYS = 365


def parse_date(value):
    return dt.date.fromisoformat(value) if value else None


def read(path):
    """Return (rows, errors). Each row is a dict with its line number under '_line'."""
    errors, rows = [], []
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or lines[0].split("\t") != COLUMNS:
        return [], [f"line 1: header must be: {' '.join(COLUMNS)}"]
    seen = set()
    for n, line in enumerate(lines[1:], start=2):
        fields = line.split("\t")
        if len(fields) != len(COLUMNS):
            errors.append(f"line {n}: {len(fields)} fields, expected {len(COLUMNS)}")
            continue
        row = dict(zip(COLUMNS, fields), _line=n)
        errors += [f"line {n}: {e}" for e in validate(row)]
        key = (row["building_block"], row["product"])
        if key in seen:
            errors.append(f"line {n}: duplicate row for {key[1]} as {key[0]}")
        seen.add(key)
        rows.append(row)
    return rows, errors


def validate(row):
    errs = []
    for col in ("building_block", "product", "vendor", "status", "source", "checked"):
        if not row[col]:
            errs.append(f"{col} is empty")
    if row["status"] and row["status"] not in STATUSES:
        errs.append(f"status '{row['status']}' is not one of {', '.join(sorted(STATUSES))}")
    for col in DATES:
        try:
            parse_date(row[col])
        except ValueError:
            errs.append(f"{col} '{row[col]}' is not YYYY-MM-DD")
    bad = {h.strip() for h in row["hosting"].split(",") if h.strip()} - HOSTING
    if bad:
        errs.append(f"hosting has unknown values: {', '.join(sorted(bad))}")
    if row["source"] and not row["source"].startswith(("http://", "https://")):
        errs.append("source is not a link")
    return errs


def derive(row, today):
    """Status the dates imply, or None when the dates do not decide it. 'discontinued' is never derived."""
    if row["status"] == "discontinued":
        return None
    ga, sup, eol = (parse_date(row[c]) for c in ("ga_date", "support_until", "eol_date"))
    if ga and today < ga:
        return "preview"
    if eol and today > eol:
        return "end-of-life"
    if sup and today <= sup:
        return "supported"
    if sup and today > sup:
        return "security-only"
    return None


def findings(rows, today):
    out = []
    for r in rows:
        name = f"{r['product']} ({r['building_block']})"
        want = derive(r, today)
        if want and want != r["status"]:
            out.append(("status", name, f"status is `{r['status']}`, dates say `{want}`"))
        checked = parse_date(r["checked"])
        if checked and (today - checked).days > STALE_DAYS:
            out.append(("stale", name, f"last checked {r['checked']}; check it against {r['source']}"))
        eol = parse_date(r["eol_date"])
        if eol and 0 <= (eol - today).days <= EOL_WARN_DAYS:
            out.append(("eol-soon", name, f"end of life on {r['eol_date']}"))
        if r["status"] in ("end-of-life", "discontinued"):
            out.append(("ended", name, f"status `{r['status']}`"))
    return out


def fix(path, rows, today):
    """Rewrite the status column where the dates decide it. Returns the number of rows changed."""
    changed = 0
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    col = COLUMNS.index("status")
    for r in rows:
        want = derive(r, today)
        if want and want != r["status"]:
            fields = lines[r["_line"] - 1].split("\t")
            fields[col] = want
            lines[r["_line"] - 1] = "\t".join(fields)
            changed += 1
    if changed:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(lines))
    return changed


def report(found, today):
    if not found:
        return f"No maintenance findings on {today}.\n"
    titles = {
        "status": "Status disagrees with its dates",
        "stale": "Not checked for over a year",
        "eol-soon": "End of life within a year",
        "ended": "End of life or discontinued",
    }
    out = [f"Maintenance findings on {today}.\n"]
    for kind, title in titles.items():
        items = [f"- {name}: {msg}" for k, name, msg in found if k == kind]
        if items:
            out += [f"\n## {title}\n", *items]
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("catalog")
    p.add_argument("--fix", action="store_true")
    p.add_argument("--report")
    p.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    a = p.parse_args(argv)
    rows, errors = read(a.catalog)
    for e in errors:
        print(f"{a.catalog}: {e}", file=sys.stderr)
    if errors:
        return 1
    if a.fix:
        n = fix(a.catalog, rows, a.today)
        print(f"{n} status value(s) updated from dates")
        rows, _ = read(a.catalog)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(report(findings(rows, a.today), a.today))
    print(f"{len(rows)} row(s) valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
