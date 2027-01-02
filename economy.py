"""Exchange rates, inflation and energy prices for the site's Economy page: <site-dir>/data/economy.json.

Fetched once per publish by the workflow, so visitors read a static file and make no API calls.
No keys needed:
  - exchange rates: fawazahmed0/exchange-api (daily, with dated snapshots for history)
  - inflation: World Bank (published yearly averages) and IMF DataMapper (estimate for this year)
  - Kenya month by month: the KNBS monthly CPI report (newest months) over the IMF CPI series (earlier ones)
  - fuel, cooking gas and electricity: the average retail price table in the same KNBS reports
  - what makes up a litre of fuel: data/fuel_pricing.json, copied by hand from EPRA's monthly notice (a scan)
A source that fails keeps its section from the last run.

Preview locally: python economy.py web/public
"""
import json
import re
import sys
import tempfile
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import certifi
import requests

FX_URLS = ("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@{tag}/v1/currencies/usd.json",
           "https://{tag}.currency-api.pages.dev/v1/currencies/usd.json")
WORLD_BANK = "https://api.worldbank.org/v2/country/{codes}/indicator/FP.CPI.TOTL.ZG"
IMF = "https://www.imf.org/external/datamapper/api/v1/PCPIPCH"
IMF_MONTHLY = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,CPI/KEN.CPI._T.YOY_PCH_PA_PT.M"
KNBS_MEDIA = "https://www.knbs.or.ke/wp-json/wp/v2/media"
KNBS_FILES = "https://www.knbs.or.ke/wp-content/uploads/"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
# Row of the KNBS average retail price table -> (key, name, unit).
ENERGY = {
    "Petrol 1 Litre": ("petrol", "Petrol", "a litre"),
    "Diesel 1 Litre": ("diesel", "Diesel", "a litre"),
    "Kerosene/Paraffin 1 Litre": ("kerosene", "Kerosene", "a litre"),
    "Gas/LPG 13 Kg": ("lpg", "Cooking gas", "13 kg refill"),
    "Electricity 50 kWh": ("power50", "Electricity", "50 kWh"),
    "Electricity 200 kWh": ("power200", "Electricity", "200 kWh"),
}

CURRENCIES = {
    "major": {"USD": "US dollar", "EUR": "Euro", "GBP": "British pound", "CNY": "Chinese yuan", "JPY": "Japanese yen",
              "CHF": "Swiss franc", "INR": "Indian rupee", "AED": "UAE dirham", "SAR": "Saudi riyal",
              "CAD": "Canadian dollar", "AUD": "Australian dollar"},
    "africa": {"UGX": "Ugandan shilling", "TZS": "Tanzanian shilling", "RWF": "Rwandan franc", "BIF": "Burundian franc",
               "ETB": "Ethiopian birr", "SSP": "South Sudanese pound", "CDF": "Congolese franc", "NGN": "Nigerian naira",
               "GHS": "Ghanaian cedi", "XOF": "West African CFA franc", "XAF": "Central African CFA franc",
               "ZAR": "South African rand", "BWP": "Botswana pula", "ZMW": "Zambian kwacha", "MUR": "Mauritian rupee",
               "EGP": "Egyptian pound", "MAD": "Moroccan dirham"},
}

# World Bank / IMF country code -> (name, group). IMF writes the euro area as EURO.
COUNTRIES = {
    "KEN": ("Kenya", "africa"), "UGA": ("Uganda", "africa"), "TZA": ("Tanzania", "africa"), "RWA": ("Rwanda", "africa"),
    "ETH": ("Ethiopia", "africa"), "NGA": ("Nigeria", "africa"), "GHA": ("Ghana", "africa"),
    "ZAF": ("South Africa", "africa"), "EGY": ("Egypt", "africa"), "MAR": ("Morocco", "africa"),
    "ZMB": ("Zambia", "africa"), "BWA": ("Botswana", "africa"), "MUS": ("Mauritius", "africa"),
    "USA": ("United States", "major"), "EMU": ("Euro area", "major"), "GBR": ("United Kingdom", "major"),
    "CHN": ("China", "major"), "JPN": ("Japan", "major"), "IND": ("India", "major"),
}
IMF_CODES = {"EMU": "EURO"}


def _get(url, **kw):
    r = requests.get(url, timeout=30, **kw)
    r.raise_for_status()
    return r.json()


def _rates(tag, get):
    """{'KES': units per US dollar, ...} for one day ('latest' or YYYY-MM-DD)."""
    error = None
    for url in FX_URLS:
        try:
            doc = get(url.format(tag=tag))
            usd = {k.upper(): v for k, v in doc["usd"].items() if isinstance(v, (int, float)) and v > 0}
            if "KES" not in usd:
                raise ValueError("no KES rate")
            return doc["date"], usd
        except Exception as e:  # the next mirror may still answer
            error = e
    raise error


def month_ends(today, months=12):
    """The last day of each of the previous `months` months, oldest first."""
    out, first = [], today.replace(day=1)
    for _ in range(months):
        last = first - timedelta(days=1)
        out.append(last.isoformat())
        first = last.replace(day=1)
    return out[::-1]


def build_fx(get=_get, today=None):
    """KES per one unit of each currency: today and at each of the last 12 month ends."""
    as_of, latest = _rates("latest", get)
    points = {}
    for day in month_ends(today or date.fromisoformat(as_of)):
        try:
            points[day] = _rates(day, get)[1]
        except Exception as e:
            print(f"  ! exchange rates {day}: {e}")
    points[as_of] = latest
    days = sorted(points)
    currencies = []
    for group, names in CURRENCIES.items():
        for code, name in names.items():
            series = [[d, float(f"{points[d]['KES'] / points[d][code]:.6g}")] for d in days if code in points[d]]
            if series and series[-1][0] == as_of:
                currencies.append({"code": code, "name": name, "group": group, "series": series})
    if not currencies:
        raise ValueError("no currencies")
    return {"as_of": as_of, "source": "fawazahmed0 exchange-api", "currencies": currencies}


def build_inflation(get=_get, year=None):
    """Yearly consumer price inflation per country: published figures and this year's IMF estimate."""
    year = year or date.today().year
    rows = {c: {"code": c, "name": n, "group": g, "history": []} for c, (n, g) in COUNTRIES.items()}
    try:
        doc = get(WORLD_BANK.format(codes=";".join(COUNTRIES)), params={"format": "json", "mrv": 6, "per_page": 200})
        for x in doc[1]:
            code, value = x.get("countryiso3code"), x.get("value")
            if code in rows and isinstance(value, (int, float)):
                rows[code]["history"].append([int(x["date"]), round(value, 2)])
    except Exception as e:
        print(f"  ! World Bank inflation: {e}")
    try:
        values = get(IMF)["values"]["PCPIPCH"]
        for code, row in rows.items():
            v = (values.get(IMF_CODES.get(code, code)) or {}).get(str(year))
            if isinstance(v, (int, float)):
                row["estimate"] = {"year": year, "value": round(v, 2)}
    except Exception as e:
        print(f"  ! IMF inflation: {e}")
    out = []
    for row in rows.values():
        row["history"].sort()
        if row["history"] or row.get("estimate"):
            out.append(row)
    if not out:
        raise ValueError("no inflation figures")
    return {"source": "World Bank, IMF", "rows": out}


@lru_cache(maxsize=None)
def _knbs_bundle():
    """The usual trusted roots plus the intermediates the KNBS server leaves out."""
    extra = Path(__file__).with_name("certs") / "knbs-chain.pem"
    with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False, encoding="ascii") as f:
        f.write(Path(certifi.where()).read_text(encoding="ascii") + "\n" + extra.read_text(encoding="ascii"))
    return f.name


def _fetch(url, **kw):
    if url.startswith("https://www.knbs.or.ke/"):
        kw["verify"] = _knbs_bundle()
    r = requests.get(url, timeout=60, **kw)
    r.raise_for_status()
    return r


def _pdf_text(content, pages=6):
    import pypdfium2
    doc = pypdfium2.PdfDocument(content)
    try:
        text = " ".join(doc[i].get_textpage().get_text_range() for i in range(min(len(doc), pages)))
    finally:
        doc.close()
    return " ".join(text.replace("\ufffe", "-").split())


def headline_rate(text, month, year):
    """Year-on-year inflation for `month` as a KNBS report states it, or None."""
    name = MONTHS[month - 1]
    found = re.search(rf"inflation (?:was|stood at|is|rose to|increased to|eased to|declined to|remained at) "
                      rf"(\d{{1,2}}(?:\.\d+)?) per ?cent in {name},? {year}", text, re.I)
    # Table 1 ends "Total 100.0000 <month on month> <year on year>".
    found = found or re.search(r"Total 100(?:\.0+)? -?\d+\.\d+ (-?\d{1,2}\.\d+)", text)
    return float(found.group(1)) if found else None


def knbs_reports(fetch=_fetch):
    """{'YYYY-MM': pdf url} for the monthly CPI reports listed on the KNBS site."""
    listing = fetch(KNBS_MEDIA, params={"search": "Consumer Price Indices and Inflation", "orderby": "date",
                                        "per_page": 24, "_fields": "source_url"}).json()
    out = {}
    for item in listing:
        url = str(item.get("source_url") or "")
        found = re.search(rf"Inflation-Rates-({'|'.join(MONTHS)})-(\d{{4}})[^/]*\.pdf$", url, re.I)
        if found and url.startswith(KNBS_FILES):
            key = f"{found.group(2)}-{MONTHS.index(found.group(1).title()) + 1:02d}"
            out.setdefault(key, url)  # newest upload first, so a corrected report wins
    return out


def build_kenya_monthly(fetch=_fetch, today=None, read_pdf=_pdf_text):
    """Kenya's year-on-year inflation for the latest 13 months, newest from KNBS itself."""
    today = today or date.today()
    values, report = {}, None
    try:
        xml = fetch(IMF_MONTHLY, params={"startPeriod": f"{today.year - 2}-01"}).text
        for period, value in re.findall(r'TIME_PERIOD="(\d{4}-M\d{2})"[^>]*?OBS_VALUE="([-\d.]+)"', xml):
            values[period.replace("-M", "-")] = (round(float(value), 1), "IMF")
    except Exception as e:
        print(f"  ! IMF monthly inflation: {e}")
    try:
        reports = knbs_reports(fetch)
        newest_imf = max(values, default="")
        # Only the months the IMF does not have yet, and always the newest report.
        wanted = sorted(reports)[-13:]
        wanted = [k for k in wanted if k > newest_imf][-6:] or wanted[-1:]
        for key in wanted:
            try:
                content = fetch(reports[key]).content
                if len(content) > 15_000_000:
                    raise ValueError("report too large")
                rate = headline_rate(read_pdf(content), int(key[5:]), int(key[:4]))
                if rate is None or not -20 < rate < 100:
                    raise ValueError("no headline figure found")
                values[key] = (rate, "KNBS")
                report = max(report or (key, reports[key]), (key, reports[key]))
            except Exception as e:
                print(f"  ! KNBS report {key}: {e}")
    except Exception as e:
        print(f"  ! KNBS inflation: {e}")
    if not values:
        raise ValueError("no monthly figures")
    months = sorted(values)[-13:]
    latest = months[-1]
    return {"month": latest, "value": values[latest][0], "source": values[latest][1],
            "url": report[1] if report and report[0] == latest else None,
            "history": [[m, values[m][0]] for m in months]}


def _shift(key, months):
    """'YYYY-MM' moved by a number of months."""
    y, m = divmod(int(key[:4]) * 12 + int(key[5:]) - 1 + months, 12)
    return f"{y}-{m + 1:02d}"


def energy_prices(text, key):
    """{item: {'YYYY-MM': KSh}} from one report: its own month, the month before and a year before."""
    months = (_shift(key, -12), _shift(key, -1), key)
    out = {}
    for label, (item, _, _) in ENERGY.items():
        # Some reports write "Electricity-200 kWh 200 kWh" or "1 ,280.96". Rows marked "(Nairobi)" do not match.
        row = re.escape(label).replace(r"Electricity\ ", "Electricity[ -]")
        if item.startswith("power"):
            row += rf"(?: {label.split(' ', 1)[1]})?"
        found = re.search(row + r" (\d{1,3}(?: ?,\d{3})*\.\d\d)" * 3, text, re.I)
        if found:
            out[item] = {m: float(v.replace(",", "").replace(" ", "")) for m, v in zip(months, found.groups())}
    return out


def build_energy(old=None, fetch=_fetch, read_pdf=_pdf_text):
    """Average retail energy prices for the latest 13 months. Reports are downloaded only to fill missing months."""
    reports = knbs_reports(fetch)
    wanted = sorted(reports)[-13:]
    if not wanted:
        raise ValueError("no reports listed")
    latest, old = wanted[-1], old or {}
    series = {i["key"]: dict(i["history"]) for i in old.get("items", [])}
    read = set(old.get("read", []))
    downloads = 0
    for key in reversed(wanted):  # newest first: an older report only fills gaps
        # The newest report is read again if KNBS replaces it.
        fresh = key == latest and old.get("url") != reports[key]
        # Each report also gives the month before, so most months need no download of their own.
        if not fresh and (key in read or all(m in series.get(k, {}) for k, _, _ in ENERGY.values()
                                            for m in (key, _shift(key, -1)))):
            continue
        if downloads == 8:  # KNBS is slow and the publish job has a time limit
            break
        downloads += 1
        try:
            content = fetch(reports[key]).content
            if len(content) > 15_000_000:
                raise ValueError("report too large")
            read.add(key)  # a report without a readable table is not downloaded again
            found = energy_prices(read_pdf(content, 30), key)
            if not found:
                raise ValueError("no price table found")
            for item, values in found.items():
                have = series.setdefault(item, {})
                for month, value in values.items():
                    if fresh or month not in have:
                        have[month] = value
        except Exception as e:
            print(f"  ! KNBS energy prices {key}: {e}")
    if not downloads:
        return old
    items = []
    for item, name, unit in ENERGY.values():
        values = series.get(item) or {}
        history = [[m, values[m]] for m in sorted(values) if _shift(latest, -12) <= m <= latest]
        if history and history[-1][0] == latest:
            items.append({"key": item, "name": name, "unit": unit, "history": history})
    if not items:
        raise ValueError("no prices for the latest month")
    return {"month": latest, "source": "KNBS", "url": reports[latest], "items": items,
            "read": sorted(read & set(wanted))}


def build_fuel(path=Path(__file__).with_name("data") / "fuel_pricing.json"):
    return json.loads(path.read_text(encoding="utf-8"))


def write_economy(site, get=_get, fetch=_fetch):
    path = Path(site) / "data" / "economy.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        doc = {}
    builds = (("fx", lambda: build_fx(get)), ("inflation", lambda: build_inflation(get)),
              ("kenya", lambda: build_kenya_monthly(fetch)),
              ("energy", lambda: build_energy(doc.get("energy"), fetch)),
              ("fuel", build_fuel))
    for key, build in builds:
        try:
            new = build()
            old = doc.get(key) or {}
            # A fallback source must not push an already published month backwards.
            if key == "kenya" and old.get("month", "") > new["month"]:
                continue
            doc[key] = new
        except Exception as e:
            print(f"  ! economy {key}: {e}")
    if not doc:
        return False
    doc["updated"] = datetime.now().astimezone().isoformat(timespec="minutes")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"Site: economy data · {len((doc.get('fx') or {}).get('currencies', []))} currencies, "
          f"{len((doc.get('inflation') or {}).get('rows', []))} inflation rows")
    return True


if __name__ == "__main__":
    write_economy(sys.argv[1] if len(sys.argv) > 1 else "web/public")
