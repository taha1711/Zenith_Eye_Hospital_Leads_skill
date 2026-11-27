#!/usr/bin/env python3
"""Put leads.json into the console template and write a ready-to-publish index.html.

  python3 build_console.py --leads leads.json --out index.html \
      --title "Zenith Eye Leads GT Road" --headline "Eye care leads along GT Road"

leads.json = {"title","subtitle","route":[{lat,lng,label,km,key?,short?}],"route_km",
              "facilities":[...], "doctors":[...]}   (see SKILL.md, Step 4)
Route stops without "km" get it computed. The same index.html works as a claude.ai
artifact (team sync through the artifact db) or self-hosted (notes saved per device).
"""
import argparse, json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads", default="leads.json")
    ap.add_argument("--template", default=os.path.join(HERE, "..", "assets", "console_template.html"))
    ap.add_argument("--out", default="index.html")
    ap.add_argument("--title", default="Zenith Eye Leads")
    ap.add_argument("--headline", default="Eye care leads")
    a = ap.parse_args()

    D = json.load(open(a.leads))
    route = D["route"]
    if any("km" not in p for p in route):
        lat0 = math.radians(sum(p["lat"] for p in route) / len(route))
        xy = lambda la, ln: (math.radians(ln) * math.cos(lat0) * 6371, math.radians(la) * 6371)
        c, prev = 0.0, None
        for p in route:
            q = xy(p["lat"], p["lng"])
            if prev:
                c += math.dist(prev, q)
            p["km"], prev = round(c, 1), q
    D.setdefault("route_km", route[-1]["km"])
    D.setdefault("subtitle", "")
    for f in D["facilities"]:
        f.setdefault("doctor_count", sum(1 for d in D.get("doctors", []) if d["facility_id"] == f["id"]))
    D.setdefault("doctors", [])

    data = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = open(a.template, encoding="utf-8").read()
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html = html.replace("__TITLE__", esc(a.title)).replace("__HEADLINE__", esc(a.headline)).replace("__DATA__", data)
    open(a.out, "w", encoding="utf-8").write(html)
    print(f"wrote {a.out}: {len(D['facilities'])} facilities, {len(D['doctors'])} doctors")


if __name__ == "__main__":
    main()
