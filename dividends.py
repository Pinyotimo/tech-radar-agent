"""NSE dividend history and next expected payouts for the site: <site-dir>/data/dividends.json.

Source: Business Radar (businessradar.co.ke), whose robots.txt allows these pages and whose terms ask
automated readers to keep a reasonable rate, so pages are fetched a few seconds apart and at most once
a week. The store (data/dividends.json) is kept, so years a page later drops stay on the site.

"Declared" rows are announced by the company. "Estimated" rows are not: they assume a company repeats
the payment it made a year earlier, and the site labels them that way.

Preview locally: python dividends.py web/public
"""
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

import requests

STORE = Path("data") / "dividends.json"
BASE = "https://businessradar.co.ke/"
CALENDAR = BASE + "nse-dividend-calendar-kenya/"
REFRESH_DAYS = 7
PAUSE = 3
# page -> (ticker, company)
PAGES = {
    "bat-kenya-dividend-history": ("BAT", "BAT Kenya"),
    "boc-kenya-dividend-history": ("BOC", "BOC Kenya"),
    "britam-dividend-history": ("BRIT", "Britam"),
    "car-and-general-dividend-history": ("CGEN", "Car & General"),
    "carbacid-dividend-history": ("CARB", "Carbacid"),
    "centum-dividend-history": ("CTUM", "Centum"),
    "cic-insurance-dividend-history": ("CIC", "CIC Insurance"),
    "co-op-bank-dividend-history": ("COOP", "Co-op Bank"),
    "crown-paints-dividend-history": ("CRWN", "Crown Paints"),
    "dtb-dividend-history": ("DTK", "Diamond Trust Bank"),
    "eabl-dividend-history": ("EABL", "EABL"),
    "equity-group-dividend-history": ("EQTY", "Equity Group"),
    "jubilee-holdings-dividend-history": ("JUB", "Jubilee Holdings"),
    "kakuzi-dividend-history": ("KUKZ", "Kakuzi"),
    "kapchorua-tea-dividend-history": ("KAPC", "Kapchorua Tea"),
    "kcb-dividend-history": ("KCB", "KCB Group"),
    "kenya-power-dividend-history": ("KPLC", "Kenya Power"),
    "kenya-re-dividend-history": ("KNRE", "Kenya Re"),
    "liberty-kenya-dividend-history": ("LBTY", "Liberty Kenya"),
    "ncba-dividend-history": ("NCBA", "NCBA Group"),
    "nse-plc-dividend-history": ("NSE", "Nairobi Securities Exchange"),
    "safaricom-dividend-history": ("SCOM", "Safaricom"),
    "sasini-dividend-history": ("SASN", "Sasini"),
    "stanbic-dividends-history": ("SBIC", "Stanbic Holdings"),
    "totalenergies-kenya-dividend-history": ("TOTL", "TotalEnergies Kenya"),
    "williamson-tea-dividend-history": ("WTK", "Williamson Tea"),
}


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self._cell = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.tables[-1].append([])
        elif tag in ("td", "th"):
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            if self.tables and self.tables[-1]:
                self.tables[-1][-1].append(" ".join("".join(self._cell).split()))
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def tables(html):
    """Each table as (lower-case header cells, rows)."""
    parser = _Tables()
    parser.feed(html)
    return [([h.lower() for h in t[0]], t[1:]) for t in parser.tables if t]


def _money(text):
    found = re.fullmatch(r"(?:KSh|KES)?\s*([\d,]+(?:\.\d+)?)", str(text).strip(), re.I)
    return float(found.group(1).replace(",", "")) if found else None


def _day(text):
    try:
        return datetime.strptime(str(text).strip(), "%d %b %Y").date().isoformat()
    except ValueError:
        return None


def yearly_totals(html):
    """(basis, {year: KES per share}) from the first year-by-year table, or ("", {})."""
    for head, rows in tables(html):
        if not head or not head[0].startswith(("financial year", "year paid")):
            continue
        col = next((i for i, h in enumerate(head) if "total" in h), None)
        if col is None:
            col = next((i for i, h in enumerate(head) if "per share" in h), None)
        if col is None:
            continue
        years = {}
        for row in rows:
            year = re.search(r"20\d\d", row[0]) if row else None
            amount = _money(row[col]) if len(row) > col else None
            if year and amount is not None and amount < 10_000:
                years[year.group(0)] = amount
        if years:
            return ("paid" if head[0].startswith("year paid") else "financial"), years
    return "", {}


def calendar_rows(html):
    """(upcoming, paid in the last 12 months) from the dividend calendar page."""
    upcoming, paid = [], []
    for head, rows in tables(html):
        if head[:1] != ["company"]:
            continue
        col = {name: i for i, name in enumerate(head)}
        if not {"type", "dividend per share", "book closure"} <= col.keys():
            continue
        for row in rows:
            if len(row) < len(head):
                continue
            name, dps = row[0], _money(row[col["dividend per share"]])
            ticker = re.search(r"\(([A-Z]{2,6})\)\s*$", name)
            if not ticker or dps is None:
                continue
            rec = {"ticker": ticker.group(1), "company": name[:ticker.start()].strip(),
                   "type": row[col["type"]], "dps": dps, "closure": _day(row[col["book closure"]])}
            if "paid on" in col:
                rec["payment"] = _day(row[col["paid on"]])
                paid.append(rec)
            elif "payment date" in col:
                rec["payment"] = _day(row[col["payment date"]])
                status = row[col["status"]] if "status" in col else ""
                rec["proposed"] = status.lower().startswith("proposed")
                upcoming.append(rec)
    return upcoming, paid


def _next_year(iso):
    d = date.fromisoformat(iso)
    return d.replace(year=d.year + 1, day=28 if (d.month, d.day) == (2, 29) else d.day).isoformat()


def expected(paid, upcoming, today):
    """Last year's payments moved on a year, where the company has not announced that one yet."""
    announced = {(r["ticker"], r["type"].lower()) for r in upcoming}
    out = []
    for r in paid:
        when = r.get("payment")
        if not when or "special" in r["type"].lower() or (r["ticker"], r["type"].lower()) in announced:
            continue
        around = _next_year(when)
        if around >= today.isoformat():
            out.append({"ticker": r["ticker"], "company": r["company"], "type": r["type"],
                        "dps": r["dps"], "around": around[:7], "last_paid": when})
    return sorted(out, key=lambda r: (r["around"], r["ticker"]))


def _get(url):
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    r.encoding = "utf-8"
    return r.text


def refresh(store, today, get=_get, pause=PAUSE):
    """The store brought up to date; anything that cannot be read keeps its last value."""
    companies = dict(store.get("companies") or {})
    out = {**store, "companies": companies}
    try:
        upcoming, paid = calendar_rows(get(CALENDAR))
        if not paid:
            raise ValueError("no paid dividends found on the calendar page")
        out.update(upcoming=upcoming, paid=paid, checked=today.isoformat())
    except Exception as e:
        print(f"  ! dividend calendar: {e}")
    read = 0
    for page, (ticker, name) in PAGES.items():
        time.sleep(pause)
        try:
            basis, years = yearly_totals(get(f"{BASE}{page}/"))
            if not years:
                raise ValueError("no yearly table")
        except Exception as e:
            print(f"  ! dividend history {ticker}: {e}")
            continue
        old = companies.get(ticker) or {}
        if old.get("basis") == basis:
            years = {**old.get("years", {}), **years}
        companies[ticker] = {"company": name, "basis": basis, "years": years, "url": f"{BASE}{page}/"}
        read += 1
    if read:
        out["history_checked"] = today.isoformat()
    print(f"  dividends: {read} of {len(PAGES)} company histories read")
    return out


def write_dividends(site, get=_get, today=None, store=STORE, pause=PAUSE):
    today = today or date.today()
    try:
        saved = json.loads(store.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    last = saved.get("history_checked")
    if not last or date.fromisoformat(last) <= today - timedelta(days=REFRESH_DAYS):
        saved = refresh(saved, today, get, pause)
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(saved, indent=1, sort_keys=True), encoding="utf-8")
    if not saved.get("companies") and not saved.get("paid"):
        return False
    upcoming = [r for r in saved.get("upcoming") or []
                if not r.get("payment") or r["payment"] >= today.isoformat()]
    payload = {"checked": saved.get("checked"), "source_url": CALENDAR, "companies": saved.get("companies") or {},
               "upcoming": sorted(upcoming, key=lambda r: (r.get("payment") or "9999", r["ticker"])),
               "expected": expected(saved.get("paid") or [], upcoming, today),
               "paid": saved.get("paid") or []}
    path = Path(site) / "data" / "dividends.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    return True


if __name__ == "__main__":
    write_dividends(sys.argv[1] if len(sys.argv) > 1 else "web/public")
