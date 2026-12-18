"""Run: python3 -m unittest discover -s scripts"""
import datetime as dt
import tempfile
import unittest
from pathlib import Path

from check import COLUMNS, findings, main, read, report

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
        return p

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


if __name__ == "__main__":
    unittest.main()
