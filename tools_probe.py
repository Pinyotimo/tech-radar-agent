import json, re, requests
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36", "Accept-Language": "en"}
def j(url):
    r = requests.get(url, headers=UA, timeout=25); return r.status_code, (r.json() if r.headers.get("content-type","").startswith("application/json") else r.text[:300])
for q in ("https://gdg.community.dev/api/search/?q=nairobi&result_types=chapter",
          "https://gdg.community.dev/api/search/?q=kenya&result_types=chapter",
          "https://gdg.community.dev/api/chapter/?country=KE",
          "https://gdg.community.dev/api/chapter_region/"):
    try:
        c, b = j(q); rs = b.get("results", b) if isinstance(b, dict) else b
        print("P bevy", q.split("api/")[1], c, len(rs) if isinstance(rs, list) else "", json.dumps(rs[:6] if isinstance(rs, list) else rs)[:1400])
    except Exception as e:
        print("P bevy ERR", q, e)
# chapter page for GDG Nairobi: find id
for slug in ("gdg-nairobi", "gdg-on-campus-university-of-nairobi-nairobi-kenya"):
    try:
        r = requests.get(f"https://gdg.community.dev/{slug}/", headers=UA, timeout=25)
        ids = re.findall(r'"chapter_id"\s*:\s*(\d+)|data-chapter-id="(\d+)"|/api/chapter/(\d+)', r.text)[:5]
        print("P bevy page", slug, r.status_code, ids, re.findall(r'"id":\s*(\d+),\s*"title":\s*"GDG Nairobi', r.text)[:3])
    except Exception as e:
        print("P bevy page ERR", slug, e)
for path in ("event_slim/for_chapter/{}/?status=Live", "chapter/{}/event/?status=Live", "event/?chapter={}&status=Live"):
    for cid in (436,):
        try:
            c, b = j("https://gdg.community.dev/api/" + path.format(cid)); rs = b.get("results", b) if isinstance(b, dict) else b
            print("P bevy ev", path, c, len(rs) if isinstance(rs, list) else "", json.dumps(rs[:2] if isinstance(rs, list) else rs)[:700])
        except Exception as e:
            print("P bevy ev ERR", path, e)
for u in ("https://www.meetup.com/find/?location=ke--Nairobi&source=EVENTS&categoryId=546&distance=fiftyMiles",
          "https://www.meetup.com/find/?keywords=developers&location=ke--Nairobi&source=EVENTS",
          "https://www.meetup.com/find/?keywords=AI&location=ke--Nairobi&source=EVENTS",
          "https://www.meetup.com/find/?location=ke--Nairobi&source=EVENTS&eventType=online&categoryId=546"):
    r = requests.get(u, headers=UA, timeout=25)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
    ap = json.loads(m.group(1))["props"]["pageProps"]["__APOLLO_STATE__"] if m else {}
    evs = [v for k, v in ap.items() if k.startswith("Event:")]
    print("P meetup", u.split("?")[1], len(evs), [ (e["title"][:40], e["dateTime"][:10], e.get("eventType"), (ap.get(e["group"]["__ref"]) or {}).get("name","")[:30]) for e in evs[:12]])
    if evs:
        e = evs[0]; ph = ap.get((e.get("displayPhoto") or {}).get("__ref",""), {})
        print("P meetup photo", json.dumps(ph)[:300], "venue" , json.dumps(e.get("venue"))[:200], "fee", e.get("feeSettings"), "keys", list(e.keys()))
