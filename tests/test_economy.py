import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import economy


def fake_get(url, **kw):
    if "currency-api" in url:
        day = "2026-12-31" if "latest" in url else url.split("@")[-1][:10]
        return {"date": day, "usd": {"kes": 130.0, "usd": 1, "eur": 0.8, "ugx": 3600}}
    if "worldbank" in url:
        return [{}, [{"countryiso3code": "KEN", "date": "2025", "value": 4.07},
                     {"countryiso3code": "KEN", "date": "2024", "value": 4.49},
                     {"countryiso3code": "UGA", "date": "2025", "value": None}]]
    return {"values": {"PCPIPCH": {"KEN": {"2026": 6.0}, "EURO": {"2026": 3.1}}}}


def down(url, **kw):
    raise OSError("offline")


class Reply:
    def __init__(self, text="", data=None, content=b""):
        self.text, self.content, self._data = text, content, data

    def json(self):
        return self._data


BASE = economy.KNBS_FILES + "2026/12/Kenya-Consumer-Price-Indices-and-Inflation-Rates-"


def fake_fetch(url, **kw):
    if url == economy.IMF_MONTHLY:
        return Reply(text='<Obs TIME_PERIOD="2026-M09" OBS_VALUE="6.7617"/><Obs TIME_PERIOD="2026-M10" OBS_VALUE="7.1"/>')
    if url == economy.KNBS_MEDIA:
        return Reply(data=[{"source_url": BASE + m + "-2026.pdf"} for m in ("December", "November", "October")]
                     + [{"source_url": "https://example.com/Inflation-Rates-December-2027.pdf"}])
    return Reply(content=url.encode())


def fake_pdf(content):
    month = content.decode().split("Rates-")[1].split("-")[0]
    rate = {"December": "7.7", "November": "7.6"}[month]
    return f"Annual consumer price inflation was {rate} per cent in {month} 2026, as measured by"


class EconomyTest(unittest.TestCase):
    def test_month_ends(self):
        days = economy.month_ends(date(2027, 1, 15), 3)
        self.assertEqual(days, ["2026-10-31", "2026-11-30", "2026-12-31"])

    def test_rates_are_shillings_per_unit(self):
        fx = economy.build_fx(fake_get)
        rows = {c["code"]: c for c in fx["currencies"]}
        self.assertEqual(rows["USD"]["series"][-1], ["2026-12-31", 130.0])
        self.assertEqual(rows["EUR"]["series"][-1][1], 162.5)
        self.assertEqual(len(rows["USD"]["series"]), 13)

    def test_inflation_merges_sources(self):
        rows = {r["code"]: r for r in economy.build_inflation(fake_get, 2026)["rows"]}
        self.assertEqual(rows["KEN"]["history"], [[2024, 4.49], [2025, 4.07]])
        self.assertEqual(rows["KEN"]["estimate"], {"year": 2026, "value": 6.0})
        self.assertEqual(rows["EMU"]["estimate"]["value"], 3.1)
        self.assertNotIn("UGA", rows)

    def test_monthly_takes_newer_months_from_knbs(self):
        m = economy.build_kenya_monthly(fake_fetch, date(2026, 12, 31), fake_pdf)
        self.assertEqual((m["month"], m["value"], m["source"]), ("2026-12", 7.7, "KNBS"))
        self.assertEqual(m["history"], [["2026-09", 6.8], ["2026-10", 7.1], ["2026-11", 7.6], ["2026-12", 7.7]])
        self.assertTrue(m["url"].endswith("December-2026.pdf"))

    def test_headline_falls_back_to_the_table(self):
        self.assertEqual(economy.headline_rate("Total 100.0000 0.7 7.7", 12, 2026), 7.7)
        self.assertIsNone(economy.headline_rate("inflation was 4.0 per cent in June 2026", 12, 2026))

    def test_energy_prices_are_read_once(self):
        read = []

        def pdf(content, pages):
            read.append(content)
            return "Petrol 1 Litre 185.59 227.85 224.85 -1.3 21.2 Electricity 200 kWh 5,530.12 5,630.56 5,600.30"

        first = economy.build_energy(None, fake_fetch, pdf)
        rows = {i["key"]: i for i in first["items"]}
        self.assertEqual(first["month"], "2026-12")
        self.assertEqual(rows["petrol"]["history"][0], ["2025-12", 185.59])
        self.assertEqual(rows["power200"]["history"][-1], ["2026-12", 5600.3])
        self.assertNotIn("diesel", rows)
        full = {"url": first["url"], "read": first["read"], "items": [{"key": k, "history": [[m, 1.0] for m in ("2026-10", "2026-11", "2026-12")]}
                                               for k, _, _ in economy.ENERGY.values()]}
        read.clear()
        self.assertIs(economy.build_energy(full, fake_fetch, pdf), full)
        self.assertEqual(read, [])

    def test_energy_table_variants(self):
        text = ("Electricity-200 kWh 200 kWh 5 ,656.22 5,476.34 5,648.30 3.1 "
                "Petrol (Nairobi) 1 Litre 186.31 214.25 214.03")
        found = economy.energy_prices(text, "2026-07")
        self.assertEqual(found, {"power200": {"2025-07": 5656.22, "2026-06": 5476.34, "2026-07": 5648.3}})

    def test_fuel_parts_add_up_to_the_pump_price(self):
        fuel = economy.build_fuel()
        for i, f in enumerate(fuel["fuels"]):
            parts = sum(item[i + 1] for g in fuel["groups"] for item in g["items"])
            self.assertAlmostEqual(parts, f["total"], delta=0.025, msg=f["name"])

    def test_failed_fetch_keeps_last_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(economy.write_economy(tmp, fake_get, down))
            path = Path(tmp) / "data" / "economy.json"
            before = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(economy.write_economy(tmp, down, down))
            after = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual((after["fx"], after["inflation"]), (before["fx"], before["inflation"]))

    def test_nothing_fetched_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(economy, "build_fuel", side_effect=OSError("missing")):
                self.assertFalse(economy.write_economy(tmp, down, down))
            self.assertFalse((Path(tmp) / "data" / "economy.json").exists())


if __name__ == "__main__":
    unittest.main()
