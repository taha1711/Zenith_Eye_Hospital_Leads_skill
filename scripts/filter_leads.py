#!/usr/bin/env python3
"""Collect Google Places results, filter them to a radius or a route corridor,
dedupe, classify and write base.json for the Zenith lead console.

Point mode:
  python3 filter_leads.py --lat 33.5955 --lng 73.0528 --radius-km 5 \
      --in /tmp/claude-tool-results --manual manual.json --out base.json

Route mode (route.json = [{"lat":..,"lng":..,"label":"Saddar","key":true,"short":"Saddar"}, ...]):
  python3 filter_leads.py --route route.json --corridor-km 3 \
      --in /tmp/claude-tool-results --manual manual.json --out base.json

--in accepts files or folders of saved places_search outputs (JSON text with a "places" list).
--manual is an optional JSON list of places copied by hand from inline results; a record may
carry "forcetype" (Eye hospital / Eye clinic / Hospital (eye dept) / Optical), "note", "hours".
"""
import argparse, glob, json, math, os, re

R_EARTH = 6371.0
EYE = re.compile(r"eye|ophthal|vision|lasik|nain|basar|nazar|optom", re.I)
OPT = re.compile(r"optic|optical|chashm", re.I)
DROP = re.compile(r"maternity|dental clinic|veterinar|laborator|pharmacy$", re.I)


def load_places(paths):
    out = {}
    files = []
    for p in paths:
        files += glob.glob(os.path.join(p, "**", "*.json"), recursive=True) if os.path.isdir(p) else [p]
    for f in files:
        try:
            d = json.load(open(f))
            txt = d[0]["text"] if isinstance(d, list) and d and isinstance(d[0], dict) and "text" in d[0] else json.dumps(d)
            places = json.loads(txt).get("places", [])
        except Exception:
            continue
        for x in places:
            if x.get("place_id") and x.get("latitude") is not None:
                out[x["place_id"]] = x
    return out


class Projector:
    def __init__(self, route, lat0):
        self.lat0 = math.radians(lat0)
        self.route = route
        self.P = [self.xy(p["lat"], p["lng"]) for p in route]
        self.cum = [0.0]
        for i in range(1, len(self.P)):
            self.cum.append(self.cum[-1] + math.dist(self.P[i - 1], self.P[i]))
        for p, c in zip(route, self.cum):
            p["km"] = round(c, 1)

    def xy(self, lat, lng):
        return (math.radians(lng) * math.cos(self.lat0) * R_EARTH, math.radians(lat) * R_EARTH)

    def project(self, lat, lng):
        q = self.xy(lat, lng)
        best = (1e9, 0.0)
        for i in range(len(self.P) - 1):
            a, b = self.P[i], self.P[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = dx * dx + dy * dy or 1e-12
            t = max(0, min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L))
            d = math.dist(q, (a[0] + t * dx, a[1] + t * dy))
            if d < best[0]:
                best = (d, self.cum[i] + t * math.sqrt(L))
        return best

    def near(self, along):
        labs = [(abs(p["km"] - along), p["label"]) for p in self.route if p.get("label")]
        return min(labs)[1] if labs else ""


def haversine(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(h))


def classify(name, forced=None):
    if forced:
        return forced
    if OPT.search(name) and not re.search(r"clinic|hospital", name, re.I):
        return "Optical"
    if EYE.search(name):
        return "Eye hospital" if re.search(r"hospital|institute|trust", name, re.I) else "Eye clinic"
    return "Hospital (eye dept)"


def clean_addr(a):
    a = re.sub(r"[A-Z0-9]{4}\+[A-Z0-9]{2,3},?\s*", "", a or "")
    a = re.sub(r"[؀-ۿ،]+", "", a)
    a = re.sub(r",\s*(Pakistan|\d{5})", "", a)
    return re.sub(r"\s{2,}", " ", a).strip(" ,")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", nargs="+", default=["/tmp/claude-tool-results"])
    ap.add_argument("--manual")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lng", type=float)
    ap.add_argument("--radius-km", type=float, default=5)
    ap.add_argument("--route")
    ap.add_argument("--corridor-km", type=float, default=3)
    ap.add_argument("--out", default="base.json")
    a = ap.parse_args()

    raw = load_places(a.inp)
    if a.manual:
        for m in json.load(open(a.manual)):
            raw[m["place_id"]] = {**raw.get(m["place_id"], {}), **m}

    if a.route:
        route = json.load(open(a.route))
        pj = Projector(route, sum(p["lat"] for p in route) / len(route))
        limit = a.corridor_km
    else:
        if a.lat is None or a.lng is None:
            ap.error("give --lat/--lng (point mode) or --route (route mode)")
        # point mode: a two-stop "route" from the pin out to the radius, so the console's strip reads as distance
        route = [{"lat": a.lat, "lng": a.lng, "label": "Pin", "key": True},
                 {"lat": a.lat, "lng": a.lng, "label": f"{a.radius_km:g} km", "key": True}]
        route[0]["km"], route[1]["km"] = 0, a.radius_km
        pj, limit = None, a.radius_km

    out, seen = [], set()
    for pid, p in raw.items():
        name = re.sub(r"\s*[؀-ۿ].*$", "", p.get("name", "")).strip() or p.get("name", "")
        if not name or DROP.search(name):
            continue
        lat, lng = p["latitude"], p["longitude"]
        if pj:
            off, along = pj.project(lat, lng)
            near = pj.near(along)
        else:
            along = haversine(a.lat, a.lng, lat, lng)
            off, near = 0.0, ""
            if along > limit:
                continue
        if pj and off > limit:
            continue
        key = (re.sub(r"\W", "", name.lower())[:14], round(lat, 3), round(lng, 3))
        if key in seen:
            continue
        seen.add(key)
        t = classify(name, p.get("forcetype"))
        out.append(dict(
            id=pid, name=name, type=t, phone=p.get("phone_number") or "", phone2="", website="",
            address=clean_addr(p.get("address")), lat=round(lat, 6), lng=round(lng, 6),
            rating=p.get("rating"), reviews=p.get("rating_count"),
            offroute_km=round(off, 1), along_km=round(along, 1), near=near,
            maps=f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lng:.6f}&query_place_id={pid}",
            hours=p.get("hours") or ((p.get("weekday_hours") or [""])[0]),
            note=p.get("note", ""),
            verified="Yes" if t != "Hospital (eye dept)" else "Unverified",
        ))
    out.sort(key=lambda x: x["along_km"])
    json.dump({"route": route, "route_km": route[-1]["km"], "facilities": out},
              open(a.out, "w"), ensure_ascii=False, indent=1)
    print(f"{len(out)} facilities written to {a.out}")


if __name__ == "__main__":
    main()
