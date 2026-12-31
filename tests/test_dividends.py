import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import dividends


def table(*rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


HISTORY = table(["Year paid", "Payments", "Total per share"], ["2026", "2", "KSh 2.30"], ["2025", "1", "Not yet announced"])
CALENDAR = (
    table(["Company", "Type", "Dividend per share", "Buy by (estimate)", "Book closure", "Payment date", "Status"],
          ["Alpha Plc (ALP)", "Final", "KSh 1.20", "-", "27 Nov 2026", "31 Jan 2027", "Register closed"])
    + table(["Company", "Type", "Dividend per share", "Book closure", "Paid on"],
            ["Alpha Plc (ALP)", "Final", "KSh 1.00", "2 Dec 2025", "30 Jan 2026"],
            ["Alpha Plc (ALP)", "Interim", "KSh 0.30", "23 Feb 2026", "27 Mar 2026"],
            ["Beta Plc (BET)", "Special", "KSh 5.00", "2 Jun 2026", "30 Jun 2026"])
)


class DividendsTest(unittest.TestCase):
    def test_yearly_totals_skips_years_without_a_figure(self):
        self.assertEqual(dividends.yearly_totals(HISTORY), ("paid", {"2026": 2.3}))
        split = table(["Financial year", "Interim (KSh)", "Final (KSh)", "Total (KSh)"], ["FY2025", "1", "2", "3.00"])
        self.assertEqual(dividends.yearly_totals(split), ("financial", {"2025": 3.0}))

    def test_estimates_leave_out_specials_and_announced_payments(self):
        upcoming, paid = dividends.calendar_rows(CALENDAR)
        rows = dividends.expected(paid, upcoming, date(2026, 12, 31))
        self.assertEqual([(r["ticker"], r["type"], r["around"]) for r in rows], [("ALP", "Interim", "2027-03")])

    def test_failed_reads_keep_the_stored_history(self):
        def offline(url):
            raise OSError("offline")

        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "store.json"
            store.write_text(json.dumps({"companies": {"ALP": {"company": "Alpha", "basis": "paid",
                                                                "years": {"2022": 1.0}, "url": ""}}}), encoding="utf-8")
            self.assertTrue(dividends.write_dividends(tmp, get=offline, today=date(2026, 12, 31), store=store, pause=0))
            out = json.loads((Path(tmp) / "data" / "dividends.json").read_text(encoding="utf-8"))
        self.assertEqual(out["companies"]["ALP"]["years"], {"2022": 1.0})


if __name__ == "__main__":
    unittest.main()
