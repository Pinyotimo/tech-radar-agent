import json, sys, os, tempfile
sys.path.insert(0, os.getcwd())
import agent, site_build
evs = agent.collect_events()
print("P counts", agent.collect_events.counts, "merged", len(evs))
for src in ("Luma", "Meetup", "GDG"):
    xs = [e for e in evs if e.get("source") == src]
    for e in xs[:4]:
        print("P ev", src, "|", e["name"][:60], "|", e["start"][:16], "|", e.get("organizer"), "|", e.get("location_type"), "| cover:", (e.get("cover") or "")[:70], "| free:", e.get("is_free"), "| city:", e.get("city"))
d = tempfile.mkdtemp()
n = site_build.write_history(d, ["SCOM", "COOP", "SBIC", "EABL", "BKG", "EGAD", "QMRT"])
for f in sorted(os.listdir(os.path.join(d, "data/history"))):
    doc = json.load(open(os.path.join(d, "data/history", f)))
    print("P hist", f, len(doc["rows"]), doc["rows"][0][0], doc["as_of"], os.path.getsize(os.path.join(d, "data/history", f)))
