"""Check catalog.tsv, blocks.tsv and relations.tsv: validate rows, derive lifecycle status from dates,
report maintenance findings. blocks.tsv and relations.tsv are read from the folder catalog.tsv is in.

Usage:
  python3 scripts/check.py catalog.tsv                 validate; exit 1 on invalid rows
  python3 scripts/check.py catalog.tsv --fix           also rewrite status where the dates say otherwise
  python3 scripts/check.py catalog.tsv --report FILE   also write the maintenance findings as markdown
  --today YYYY-MM-DD overrides the date (for tests).
"""
import argparse
import datetime as dt
import re
import sys
from pathlib import Path

COLUMNS = [
    "building_block", "product", "vendor", "licence", "licence_changed", "hosting", "regions", "status",
    "ga_date", "support_until", "eol_date", "latest_release", "source", "checked",
]
BLOCK_COLUMNS = ["building_block", "depends_on"]
RELATION_COLUMNS = ["from", "relation", "to", "constraint", "source", "checked"]
STATUSES = {"preview", "supported", "security-only", "end-of-life", "discontinued"}
ENDED = {"end-of-life", "discontinued"}
HOSTING = {"saas", "paas", "self-hosted"}
RELATIONS = {"requires", "supports", "replaces"}
DATES = ["licence_changed", "ga_date", "support_until", "eol_date", "checked"]
STALE_DAYS = 365
EOL_WARN_DAYS = 365
CONSTRAINT = re.compile(r"^(>=|<=|>|<|==)\s*(\d+(?:\.\d+)*)$")


def parse_date(value):
    return dt.date.fromisoformat(value) if value else None


def split_list(value):
    return [v.strip() for v in value.split(",") if v.strip()]


def read_tsv(path, columns):
    """Return (rows, errors). Each row is a dict with its line number under '_line'."""
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or lines[0].split("\t") != columns:
        return [], [f"line 1: header must be: {' '.join(columns)}"]
    rows, errors = [], []
    for n, line in enumerate(lines[1:], start=2):
        fields = line.split("\t")
        if len(fields) != len(columns):
            errors.append(f"line {n}: {len(fields)} fields, expected {len(columns)}")
            continue
        rows.append(dict(zip(columns, fields), _line=n))
    return rows, errors


def read(path):
    """Read and validate catalog.tsv. Returns (rows, errors)."""
    rows, errors = read_tsv(path, COLUMNS)
    seen = set()
    for row in rows:
        errors += [f"line {row['_line']}: {e}" for e in validate(row)]
        key = (row["building_block"], row["product"])
        if key in seen:
            errors.append(f"line {row['_line']}: duplicate row for {key[1]} as {key[0]}")
        seen.add(key)
    return rows, errors


def validate(row):
    errs = []
    for col in ("building_block", "product", "vendor", "status", "source", "checked"):
        if not row[col]:
            errs.append(f"{col} is empty")
    if row["status"] and row["status"] not in STATUSES:
        errs.append(f"status '{row['status']}' is not one of {', '.join(sorted(STATUSES))}")
    errs += check_dates(row, DATES)
    bad = set(split_list(row["hosting"])) - HOSTING
    if bad:
        errs.append(f"hosting has unknown values: {', '.join(sorted(bad))}")
    if row["source"] and not row["source"].startswith(("http://", "https://")):
        errs.append("source is not a link")
    return errs


def check_dates(row, cols):
    errs = []
    for col in cols:
        try:
            parse_date(row[col])
        except ValueError:
            errs.append(f"{col} '{row[col]}' is not YYYY-MM-DD")
    return errs


def check_blocks(blocks, catalog_rows):
    """Returns (errors in blocks.tsv, errors in catalog.tsv): unknown dependencies, cycles, unlisted blocks."""
    errors, deps = [], {}
    for b in blocks:
        name = b["building_block"]
        if not name:
            errors.append(f"line {b['_line']}: building_block is empty")
        elif name in deps:
            errors.append(f"line {b['_line']}: duplicate block {name}")
        deps[name] = split_list(b["depends_on"])
    for b in blocks:
        for d in split_list(b["depends_on"]):
            if d not in deps:
                errors.append(f"line {b['_line']}: depends on unknown block '{d}'")
    state = {}

    def visit(n, path):
        state[n] = "open"
        for d in deps.get(n, []):
            if state.get(d) == "open":
                errors.append(f"cycle: {' -> '.join(path + [n, d])}")
            elif d in deps and d not in state:
                visit(d, path + [n])
        state[n] = "done"

    for n in deps:
        if n not in state:
            visit(n, [])
    missing = sorted({r["building_block"] for r in catalog_rows} - set(deps))
    return errors, [f"block '{m}' is not listed in blocks.tsv" for m in missing]


def version_of(product):
    m = re.search(r"\d+(?:\.\d+)*", product)
    return tuple(int(p) for p in m.group().split(".")) if m else None


def in_family(product, name):
    """'PHP 8.4' is in the family 'PHP'; a name without a version matches only itself."""
    return product == name or product.startswith(name + " ")


def satisfies(version, constraint):
    """Alternatives split by '|', each a comma-separated AND. A version line is compared at its own
    precision: line 22 meets '>=22.22.3' because that patch is in the line."""
    for alternative in constraint.split("|"):
        ok = True
        for part in split_list(alternative):
            op, want = CONSTRAINT.match(part).groups()
            want = tuple(int(p) for p in want.split("."))[:len(version)]
            have = version[:len(want)]
            ok &= {">=": have >= want, "<=": have <= want, ">": have > want, "<": have < want, "==": have == want}[op]
        if ok:
            return True
    return False


def check_relations(relations, catalog_rows):
    products = {r["product"] for r in catalog_rows}
    errors, seen = [], set()
    for r in relations:
        where = f"line {r['_line']}"
        if r["from"] not in products:
            errors.append(f"{where}: from '{r['from']}' is not a product in catalog.tsv")
        if r["relation"] not in RELATIONS:
            errors.append(f"{where}: relation '{r['relation']}' is not one of {', '.join(sorted(RELATIONS))}")
        if not any(in_family(p, r["to"]) for p in products):
            errors.append(f"{where}: to '{r['to']}' matches no product in catalog.tsv")
        alternatives = r["constraint"].split("|")
        if not all(CONSTRAINT.match(c) for c in split_list(r["constraint"].replace("|", ","))) or (
                len(alternatives) > 1 and not all(split_list(a) for a in alternatives)):
            errors.append(f"{where}: constraint '{r['constraint']}' is not like '>=8.2', '>=8.2, <9' or '>=20, <21 | >=22'")
        if not r["source"].startswith(("http://", "https://")):
            errors.append(f"{where}: source is not a link")
        if not r["checked"]:
            errors.append(f"{where}: checked is empty")
        errors += [f"{where}: {e}" for e in check_dates(r, ["checked"])]
        key = (r["from"], r["relation"], r["to"])
        if key in seen:
            errors.append(f"{where}: duplicate relation {' '.join(key)}")
        seen.add(key)
    return errors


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


def findings(rows, today, relations=()):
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
        if r["status"] in ENDED:
            out.append(("ended", name, f"status `{r['status']}`"))
    for rel in relations:
        label = f"{rel['from']} {rel['relation']} {rel['to']} {rel['constraint']}".strip()
        checked = parse_date(rel["checked"])
        if checked and (today - checked).days > STALE_DAYS:
            out.append(("stale", label, f"last checked {rel['checked']}; check it against {rel['source']}"))
        if rel["relation"] != "requires":
            continue
        targets = [r for r in rows if in_family(r["product"], rel["to"])
                   and (not rel["constraint"] or (version_of(r["product"])
                                                  and satisfies(version_of(r["product"]), rel["constraint"])))]
        if not targets:
            out.append(("requires", label, "no catalog row meets this requirement"))
        elif all(r["status"] in ENDED for r in targets):
            out.append(("requires", label, "every catalog row that meets it has ended: "
                        + ", ".join(r["product"] for r in targets)))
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
        "requires": "Requirement not met by any live catalog row",
    }
    out = [f"Maintenance findings on {today}.\n"]
    for kind, title in titles.items():
        items = [f"- {name}: {msg}" for k, name, msg in found if k == kind]
        if items:
            out += [f"\n## {title}\n", *items]
    return "\n".join(out) + "\n"


def load(catalog):
    """Read and validate all three files. Returns (rows, relations, errors as 'file: line n: message')."""
    folder = Path(catalog).parent
    blocks_path, relations_path = folder / "blocks.tsv", folder / "relations.tsv"
    rows, errs = read(catalog)
    errors = [f"{catalog}: {e}" for e in errs]
    blocks, errs = read_tsv(blocks_path, BLOCK_COLUMNS)
    block_errs, catalog_errs = check_blocks(blocks, rows)
    errors += [f"{blocks_path}: {e}" for e in errs + block_errs] + [f"{catalog}: {e}" for e in catalog_errs]
    relations, errs = read_tsv(relations_path, RELATION_COLUMNS)
    errors += [f"{relations_path}: {e}" for e in errs + check_relations(relations, rows)]
    return rows, relations, errors


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("catalog")
    p.add_argument("--fix", action="store_true")
    p.add_argument("--report")
    p.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    a = p.parse_args(argv)
    rows, relations, errors = load(a.catalog)
    for e in errors:
        print(e, file=sys.stderr)
    if errors:
        return 1
    if a.fix:
        n = fix(a.catalog, rows, a.today)
        print(f"{n} status value(s) updated from dates")
        rows, _ = read(a.catalog)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(report(findings(rows, a.today, relations), a.today))
    print(f"{len(rows)} catalog row(s), {len(relations)} relation(s) valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
