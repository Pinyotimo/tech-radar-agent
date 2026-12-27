import json, re, requests
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36", "Accept-Language": "en"}
r = requests.get("https://www.meetup.com/find/?keywords=tech&location=ke--Nairobi&source=EVENTS", headers=UA, timeout=20)
m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
print("P meetup next_data", bool(m), len(m.group(1)) if m else 0)
if m:
    nd = json.loads(m.group(1))
    def walk(o, path=""):
        if isinstance(o, dict):
            if o.get("__typename") == "Event":
                yield path, o
            for k, v in o.items():
                yield from walk(v, path + "/" + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                yield from walk(v, path + f"[{i}]")
    evs = list(walk(nd))
    print("P meetup events", len(evs), evs[0][0] if evs else "")
    for p, e in evs[:2]:
        print("P meetup ev", json.dumps(e)[:1800])
    refs = [k for k in json.dumps(nd)[:0]]
    st = nd.get("props", {}).get("pageProps", {})
    print("P meetup pageProps keys", list(st.keys())[:20])
    ap = st.get("__APOLLO_STATE__") or {}
    keys = list(ap.keys())
    print("P apollo keys", len(keys), keys[:12])
    for k in keys:
        if k.startswith("Group:"):
            print("P apollo group", json.dumps(ap[k])[:600]); break
    for k in keys:
        if k.startswith("Venue:"):
            print("P apollo venue", json.dumps(ap[k])[:400]); break
b = requests.get("https://gdg.community.dev/api/event/?chapter_country=KE&status=Live", headers=UA, timeout=30).json()
res = b.get("results", [])
print("P bevy count", b.get("count"), "keys", list(res[0].keys()) if res else None)
ke = [x for x in res if "Kenya" in json.dumps(x.get("chapter", "")) or "Nairobi" in json.dumps(x)]
print("P bevy kenya-ish", len(ke))
for x in res[:2] + ke[:3]:
    print("P bevy ev", json.dumps({k: x.get(k) for k in ("title", "start_date", "end_date", "url", "event_type_title", "chapter", "venue_city", "venue_name", "cropped_picture_url", "status", "audience_type", "allows_cohosting")})[:900])
for q in ("https://gdg.community.dev/api/search/?result_types=upcoming_event&country_code=KE&city=Nairobi",
          "https://gdg.community.dev/api/chapter_region/?country=KE",
          "https://gdg.community.dev/api/search/?result_types=chapter&country_code=KE"):
    try:
        j = requests.get(q, headers=UA, timeout=20).json()
        rs = j.get("results", j if isinstance(j, list) else [])
        print("P bevy q", q.split("api/")[1], len(rs), json.dumps(rs[:3])[:900])
    except Exception as e:
        print("P bevy q ERR", q, e)
for rng, per in (("max", "daily"), ("max", "weekly"), ("All", "daily"), ("10Y", "weekly"), ("1Y", "daily")):
    try:
        j = requests.get(f"https://stockanalysis.com/api/symbol/a/nase-scom/history?range={rng}&period={per}", headers=UA, timeout=20).json()
        d = j.get("data") or []
        print("P sa", rng, per, j.get("status"), len(d), d[-1]["t"] if d else None, d[0]["t"] if d else None)
    except Exception as e:
        print("P sa ERR", rng, per, e)
for s in ("coop", "sbic", "eabl", "bkg", "egad", "qmrt"):
    try:
        j = requests.get(f"https://stockanalysis.com/api/symbol/a/nase-{s}/history?range=max&period=daily", headers=UA, timeout=20).json()
        d = j.get("data") or []
        print("P sa sym", s, j.get("status"), len(d), d[-1]["t"] if d else None)
    except Exception as e:
        print("P sa sym ERR", s, e)
