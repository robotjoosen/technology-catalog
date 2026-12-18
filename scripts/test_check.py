"""Run: python3 -m unittest discover -s scripts"""
import datetime as dt
import tempfile
import unittest
from pathlib import Path

from check import BLOCK_COLUMNS, COLUMNS, RELATION_COLUMNS, findings, load, main, read, report

TODAY = dt.date(2026, 12, 18)
HEADER = "\t".join(COLUMNS)


def row(**kw):
    base = dict(
        building_block="relational database", product="PostgreSQL 17", vendor="PostgreSQL Global Development Group",
        licence="PostgreSQL", licence_changed="", hosting="self-hosted,paas", regions="", status="supported",
        ga_date="2024-09-26", support_until="2029-11-08", eol_date="2029-11-08", latest_release="",
        source="https://www.postgresql.org/support/versioning/", checked="2026-12-01",
    )
    base.update(kw)
    return "\t".join(base[c] for c in COLUMNS)


class Check(unittest.TestCase):
    def write(self, *rows):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = Path(self.tmp.name) / "catalog.tsv"
        p.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8")
        self.side("blocks.tsv", BLOCK_COLUMNS, "language\t", "relational database\t", "web framework\tlanguage")
        self.side("relations.tsv", RELATION_COLUMNS)
        return p

    def side(self, name, columns, *rows):
        (Path(self.tmp.name) / name).write_text("\n".join(["\t".join(columns), *rows]) + "\n", encoding="utf-8")

    def test_valid_row(self):
        rows, errors = read(self.write(row()))
        self.assertEqual(errors, [])
        self.assertEqual(findings(rows, TODAY), [])

    def test_header_must_match(self):
        p = self.write()
        p.write_text("product\tstatus\n", encoding="utf-8")
        self.assertIn("header", read(p)[1][0])

    def test_invalid_values(self):
        _, errors = read(self.write(row(status="active", eol_date="11/2029", hosting="cloud", source="")))
        text = " ".join(errors)
        for expected in ("status 'active'", "eol_date '11/2029'", "hosting has unknown values: cloud", "source is empty"):
            self.assertIn(expected, text)

    def test_field_count_and_duplicate(self):
        _, errors = read(self.write(row(), row(), "only\ttwo"))
        self.assertTrue(any("duplicate" in e for e in errors))
        self.assertTrue(any("2 fields" in e for e in errors))

    def test_status_follows_dates(self):
        rows, _ = read(self.write(
            row(product="A", status="supported", support_until="2026-01-01", eol_date="2027-01-01"),
            row(product="B", status="supported", eol_date="2026-01-01", support_until="2025-01-01"),
            row(product="C", status="supported", ga_date="2027-03-01"),
            row(product="D", status="discontinued", eol_date="2020-01-01", support_until="2019-01-01"),
        ))
        got = {name.split(" (")[0]: msg for kind, name, msg in findings(rows, TODAY) if kind == "status"}
        self.assertIn("`security-only`", got["A"])
        self.assertIn("`end-of-life`", got["B"])
        self.assertIn("`preview`", got["C"])
        self.assertNotIn("D", got)  # discontinued is set by hand, never derived

    def test_stale_and_eol_soon(self):
        rows, _ = read(self.write(row(checked="2025-06-01", eol_date="2027-06-01", support_until="2026-12-31")))
        kinds = {k for k, _, _ in findings(rows, TODAY)}
        self.assertEqual(kinds, {"stale", "eol-soon"})

    def test_fix_rewrites_only_status(self):
        p = self.write(row(product="A", support_until="2026-01-01", eol_date="2027-01-01"), row(product="B"))
        before = p.read_text(encoding="utf-8").split("\n")
        self.assertEqual(main([str(p), "--fix", "--today", "2026-12-18"]), 0)
        after = p.read_text(encoding="utf-8").split("\n")
        self.assertEqual(after[1].split("\t")[7], "security-only")
        self.assertEqual(after[1].replace("security-only", "supported"), before[1])
        self.assertEqual(after[2], before[2])

    def test_report_lists_findings(self):
        rows, _ = read(self.write(row(status="end-of-life", eol_date="2020-01-01", support_until="2019-01-01")))
        text = report(findings(rows, TODAY), TODAY)
        self.assertIn("## End of life or discontinued", text)
        self.assertEqual(report([], TODAY), "No maintenance findings on 2026-12-18.\n")

    def test_main_fails_on_invalid(self):
        self.assertEqual(main([str(self.write(row(status="bogus"))), "--today", "2026-12-18"]), 1)


    def test_blocks_unknown_dependency_cycle_and_unlisted(self):
        p = self.write(row(building_block="cache"))
        self.side("blocks.tsv", BLOCK_COLUMNS, "a\tb", "b\ta", "c\tmissing")
        text = " ".join(load(p)[2])
        self.assertIn("depends on unknown block 'missing'", text)
        self.assertIn("cycle: a -> b -> a", text)
        self.assertIn("block 'cache' is not listed in blocks.tsv", text)

    def test_relations_validated_against_catalog(self):
        p = self.write(row(product="Symfony 7.4", building_block="web framework"), row(product="PHP 8.4", building_block="language"))
        self.side("relations.tsv", RELATION_COLUMNS,
                  "Symfony 7.4\trequires\tPHP\t>=8.2\thttps://symfony.com/releases/7.4\t2026-12-01",
                  "Symfony 7\tneeds\tRuby\tabout 8\tnot-a-link\t")
        text = " ".join(load(p)[2])
        self.assertNotIn("line 2", text)
        for expected in ("from 'Symfony 7'", "relation 'needs'", "to 'Ruby'", "constraint 'about 8'",
                         "source is not a link", "checked is empty"):
            self.assertIn(expected, text)

    def test_requires_met_only_by_ended_rows(self):
        p = self.write(row(product="Symfony 7.4", building_block="web framework"),
                       row(product="PHP 8.1", building_block="language", status="end-of-life",
                           support_until="2023-11-25", eol_date="2025-12-31"),
                       row(product="PHP 8.4", building_block="language"))
        rel = "Symfony 7.4\trequires\tPHP\t{}\thttps://symfony.com/releases/7.4\t2026-12-01"
        self.side("relations.tsv", RELATION_COLUMNS, rel.format(">=8.2"))
        rows, rels, errors = load(p)
        self.assertEqual(errors, [])
        self.assertEqual([k for k, _, _ in findings(rows, TODAY, rels) if k == "requires"], [])
        self.side("relations.tsv", RELATION_COLUMNS, rel.format("<8.2"))
        rows, rels, _ = load(p)
        got = [m for k, _, m in findings(rows, TODAY, rels) if k == "requires"]
        self.assertEqual(got, ["every catalog row that meets it has ended: PHP 8.1"])
        self.side("relations.tsv", RELATION_COLUMNS, rel.format(">=9"))
        rows, rels, _ = load(p)
        self.assertIn("no catalog row meets", findings(rows, TODAY, rels)[-1][2])


    def test_constraint_alternatives_and_line_precision(self):
        from check import satisfies
        self.assertTrue(satisfies((22,), ">=22.22.3, <23 | >=24.15, <25"))
        self.assertTrue(satisfies((24,), ">=22.22.3, <23 | >=24.15, <25"))
        self.assertFalse(satisfies((23,), ">=22.22.3, <23 | >=24.15, <25"))
        self.assertTrue(satisfies((8, 5), ">=8.2, <=8.5"))
        self.assertFalse(satisfies((8, 6), ">=8.2, <=8.5"))
        p = self.write(row(product="X 1", building_block="language"))
        self.side("relations.tsv", RELATION_COLUMNS, "X 1\trequires\tPostgreSQL\t>=1 | \thttps://a.b\t2026-12-01")
        self.assertIn("constraint '>=1 | '", " ".join(load(p)[2]))


if __name__ == "__main__":
    unittest.main()
