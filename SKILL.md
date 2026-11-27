---
name: "zenith-eye-hospital-leads"
description: "Use when the user gives a location or a journey (point + radius, or start → destination + corridor km) and wants Zenith Surgical leads of eye hospitals, eye clinics and eye specialists as an interactive lead console."
---

# Zenith Surgical – Eye Hospital & Eye Specialist Leads

Builds a calling/lead sheet for **Zenith Surgical** (surgical & ophthalmic equipment sales). Target: eye hospitals, eye clinics, general hospitals with an eye (ophthalmology) department, and the eye specialists who work there.

Two modes:
- **Point mode:** a location (`lat, lng`, a Google Maps link, or an area/city name) + a **radius** in km (default 5 km).
- **Route / corridor mode:** "I'm travelling from A to B, find clinics within X km of the whole journey". Start + destination + corridor width (default 3 km).

Short Maps links (`maps.app.goo.gl`) usually can't be fetched (robots blocked). Don't stall: geocode the place name the user also gave with `places_search`, state the assumed start point / road in one line at the top, and carry on. If only a link and nothing else is given, ask for the name or `lat, lng`.

Optional: target lead count, include/skip general hospitals, include optical shops (skip by default). Don't ask questions you can default. Start right away.

### Route mode specifics
1. Pick the realistic road (e.g. Rawalpindi → Gujar Khan = GT Road / N-5 via Al-Shifa, DHA-2, T-Chowk, Rawat, Mandra; the Expressway via Koral is the alternative, mention it).
2. Build a waypoint polyline: `places_search` the landmarks along the road (chowks, toll plaza, towns), 1 result each, and use their coordinates. Name the key ones (they become station labels).
3. Search area by area along the road (each town/sector × eye hospital / eye clinic / eye specialist / hospital), with `location_bias` near that stretch.
4. Filter by **distance to the polyline** (project each place onto the segments in a local equirectangular km projection) ≤ corridor km, and store `along_km` (distance from start along the route), `offroute_km` and `near` (nearest named station). Sort by `along_km`.
5. Store each route waypoint with its cumulative `km` in the JSON so the UI can place station labels exactly.

---

## Step 1: Search places (cast a wide net)

Use `places_search` with `location_bias_lat`, `location_bias_lng`, `location_bias_radius` = radius in metres.

Each query returns at most ~10 places, so one query per category is NOT enough.

1. **Find the area names first.** Run a generic query ("eye hospital", "hospital"). From the addresses, note the 5–10 neighbourhoods, sectors, markets and medical hubs inside the radius.
2. **Category × area queries**, every query meaningfully different:

| Type label | Example queries |
|---|---|
| Eye hospital | eye hospital, eye trust hospital, LRBT / Al-Shifa / Al-Ibrahim / Layton Rahmatulla eye hospital, `eye hospital <area>` |
| Eye clinic | eye clinic, eye care centre, ophthalmologist, eye specialist, eye surgeon, lasik centre, cataract surgery, retina clinic |
| Hospital (eye dept) | hospital, general hospital, teaching hospital, medical complex, trust hospital, DHQ / THQ hospital |
| Optical (only if asked) | optician, optical store |

Aim for 15–25 queries, batched (up to 10 per call). Stop when new batches mostly repeat.

**Capturing results:** large `places_search` outputs are saved to `/tmp/claude-tool-results/*/*.json` (text JSON with a `places` list): parse all of them with one Python script into `raw.json` keyed by `place_id`. Small outputs come back inline only: copy the relevant ones into a `manual.json` by hand (name, address, lat, lng, phone, place_id, rating) so nothing is lost.

**Skip:** labs, pharmacies, dental-only, vet, permanently closed, outside the city.

## Step 2: Filter to radius, dedupe, add map links

Put every result in a JSON list and, in a short Python script: haversine distance from the pin (or distance to the route polyline in route mode), drop anything outside the radius, dedupe by name + rounded lat/lng, sort by distance.

Merge duplicates that are really one facility: a doctor's own Google listing at a hospital address (e.g. "Dr X Ophthalmologist" at Al-Shifa) becomes a **doctor** of that hospital, not a separate facility; same for emergency / institute listings of the same hospital. Drop pure optical shops, labs, maternity homes and dental-only places unless asked.

For each place keep: name, type, phone, address (short, drop Urdu duplicate and plus codes), lat, lng, website, place_id.

Shareable location link:
`https://www.google.com/maps/search/?api=1&query=<lat>,<lng>&query_place_id=<place_id>` (without place_id if missing).

## Step 3: Check for eye specialists (the important part)

- **Eye hospitals / eye clinics:** they are leads by default; still look for the doctors.
- **General hospitals:** keep only if an eye department or eye specialist is confirmed (or mark "Unverified" in Notes and put them at the bottom).

For each facility, most valuable first (big hospitals, eye hospitals):
1. Open the website (WebFetch) → look for "Departments", "Ophthalmology", "Eye", "Our Doctors", "Consultants".
2. If no site or nothing found, web search: `"<hospital name>" ophthalmologist`, `"<hospital name>" eye specialist`, and check Marham.pk / Oladoc.com doctor listings for that hospital.
3. Record per doctor: full name, qualifications (e.g. MBBS, FCPS Ophthalmology), designation (Consultant / HOD / Surgeon), sub-specialty (cataract, retina, glaucoma, LASIK, paeds), timings if shown, a publicly listed contact number, and the source URL.

Useful sources: the hospital's own site; Oladoc hospital pages (`oladoc.com/pakistan/<city>/h/<hospital>/<id>/s/eye-specialist`) list doctors, qualifications and often the reception number; Marham and Healthwire area pages; Google review text often names the treating doctor. A name taken only from reviews gets `source: "Google review"` and a note "confirm full name at reception".

Phone rules:
- Only numbers actually published (hospital site, Google listing, doctor's own clinic page, directories).
- Label every number: `Hospital reception`, `Eye dept`, `Doctor's clinic`, or `Booking platform (Marham/Oladoc)`.
- **Never guess or construct a number**; don't dig for personal/private mobiles that the doctor hasn't published professionally.

Keep a list of source URLs for the final "Sources" section.

## Step 4: Data model

Save the cleaned data as `leads.json` with two lists, `facilities` and `doctors` (fields below). Every facility gets a stable `id` (place_id, else a slug of name + rounded lat/lng); every doctor gets an `id` and a `facility_id`. The same JSON drives the interactive UI (Step 5) and any sheet/CSV export (Step 6).

Title: `Zenith Surgical – Eye Care Leads (<Area> <R> km)`. Time zone `Asia/Karachi` unless the pin is elsewhere.

### Facility fields

| Col | Content |
|---|---|
| A Name | facility name |
| B Type | dropdown: Eye hospital, Eye clinic, Hospital (eye dept), Optical |
| C Phone | text, e.g. `+92 51 1234567` |
| D Phone 2 / WhatsApp | if published |
| E Website | domain |
| F Address | short |
| G Latitude | 6 decimals |
| H Longitude | 6 decimals |
| I Map link | shareable Google Maps link |
| J Distance (km) | 1 decimal |
| K Eye specialists | count + names, e.g. `3 – Dr A, Dr B, Dr C` |
| L Eye dept verified | Yes / No / Unverified |
| M Status | dropdown: Not contacted (gray), Called (purple), Follow-up (amber), Interested (green), Demo/Quote sent (blue), Not interested (red). Default Not contacted |
| N Notes | e.g. services (cataract, LASIK, OT), rating, hours |

### Doctor fields

| Col | Content |
|---|---|
| A Doctor name | |
| B Qualifications | |
| C Designation / Specialty | |
| D Facility | must match a Facilities name |
| E Contact number | published only |
| F Number type | Hospital reception / Eye dept / Doctor's clinic / Booking platform |
| G Timings | if shown |
| H Source | URL |
| I Status | same dropdown as Facilities |
| J Notes | |

Sort facilities by distance, doctors by their facility's distance.

## Step 5: Build the interactive Lead Console (main deliverable)

A single self-contained HTML page published as an artifact (hand-built page; the Data/Dashboard type is for read-only charts, this is a working CRM). Before writing it, read the artifact server's `guide` (topics `pages` and `design`) and `describe_capabilities` for `db` and `downloads`.

**Mobile-first** (the user mostly works from a phone), clean medical look (white/teal, one accent), light + dark mode, big tap targets.

### Layout
1. **Header:** title, area + radius, last updated date.
2. **KPI tiles:** Facilities, Eye doctors, With phone, Called, Interested, Follow-ups due today. Tapping a tile filters the list.
3. **Search + filters:** search box (name, doctor, area); chips for Type, Status, "Has doctors", "Has phone", "Eye dept verified"; distance slider (0–R km); sort by Distance / Name / Doctor count / Last contacted.
4. **The picture (custom SVG, no map tiles):** artifact pages block remote images, so tile maps (Leaflet/OSM) don't render. Use:
   - **Route mode:** a transit-line strip: the road as one thick line, named stations as rings with labels (alternate two label rows; on phones < 520 px show only 4–5 key stations), each lead a dot stacked above its km position, coloured by status, shape by type (ring = eye hospital, square = general hospital, small = optical). Dots of filtered-out leads fade. Tap a dot → opens the facility.
   - **Point mode:** an SVG "radar": centre pin, distance rings, dots by bearing/distance, coloured by status.
   - Below it, a **List** of cards: name, type chip, km / distance, doctor count, status pill, follow-up date.
5. **Facility detail (drawer / bottom sheet):** address, website, rating/notes, and action buttons:
   - **Call** (`tel:`), **WhatsApp** (`https://wa.me/92XXXXXXXXXX`; convert numbers to international format, landlines get no WhatsApp button), **Open in Google Maps**, **Copy location link**, **Share** (`navigator.share`, fallback copy), **Website**.
   - **Doctors list:** name, qualifications, specialty, timings, number with its type label (Reception / Eye dept / Clinic / Booking platform), Call + WhatsApp buttons, source link.
   - **CRM fields:** Status dropdown, follow-up date, notes, and a **Log call** button (adds a timestamped entry: outcome + short note). Doctors get their own status + notes too.
6. **Export:** CSV download of the current filtered view (facilities and doctors), via the `downloads` capability; if `window.claude` is absent (self-hosted copy) use a Blob `<a download>`; else copy to clipboard.
7. **Import sheet + Template buttons:**
   - *Template* downloads a CSV with headings: Name, Type, Phone, Phone 2, Website, Address, Latitude, Longitude, Map link, Notes, Doctor name, Doctor qualification, Doctor specialty, Doctor phone, Doctor number type, Doctor timings (two sample rows). Extra doctors = extra rows with the same Name (or blank Name under the facility row).
   - *Import sheet* takes `.csv` (own small parser) or `.xlsx/.xls` (lazy-load SheetJS `https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js`). Map headings by regex (check the doctor-specific and "number type" patterns before the generic phone/name ones). Skip names already in the console. Missing type → guess from the name. With lat/long, compute `along_km` / `offroute_km` / `near` in JS with the same projection; without, show "No location" and keep it off the strip.
   - Show a preview panel (count of leads/doctors, matched columns, skipped rows, rows without location, first 40 rows) with Add / Cancel.
   - Store imported leads in db collection `imported/<slug>` as `{f: facility, docs: [...]}` (fallback `localStorage`), mark them `imported: true` with an "Imported" tag and a "Remove this imported lead" button. Clone db snapshots before use (they're frozen) and re-sanitise `maps` (https only) and `website` on load.

### Data & state
- Embed `leads.json` in a `<script type="application/json">` block (escape `<` as `<`). Render every value with `textContent` / escaping; only link URLs starting with `https://` (plus `tel:` / `wa.me` you build yourself).
- Persist status, notes, follow-ups and call logs in the artifact **db** (`capabilities: {db:{}, user:{}}`) at `crm/<facility_id>` and `crm_doctors/<doctor_id>`, storing `updatedBy` and `updatedAt`, so the whole sales team shares one pipeline and Claude can read it back later. Subscribe once, 10 s loading timeout, handle an empty db, one write per change.
- If `db` resolves `null`, fall back to `localStorage` (wrapped in try/catch) and show a small "saved on this device only" note.
- Publish the page first, then `declare_capabilities` with `{db:{}, user:{scopes:["profile"]}, downloads:true}` (profile shows teammate names on "updated by"), then reload-check it. Republishing with `publish_files` (mode patch) keeps the declaration.
- Build from a `template.html` with a `__DATA__` placeholder plus a small `inject.py`, so data and code can be updated separately.

### Website copy (when the user wants it on their own site)
The same `index.html` runs self-hosted: `window.claude` is missing, so notes fall back to `localStorage` (per device, no team sync) and export uses a Blob download. Send it with `SendUserFile` as `zenith-eye-leads-<area>.html` and say plainly what changes outside claude.ai. Embedding the claude.ai artifact in an iframe isn't something to promise. For shared notes on their own website a backend is needed (Google Sheet / Supabase), so offer to plan that.

### Check before handing over
Use Playwright with `/usr/bin/google-chrome` (`--no-sandbox`) on the local file at 1280 px and 390 px: no page errors, no horizontal scroll (`scrollWidth` = viewport), station labels don't collide, drawer opens, a status change sticks after reload, and a test CSV import (with a duplicate name and a row without lat/long) previews and adds correctly. Look at the screenshots once, fix, publish. No emoji icons in the UI.

## Step 6: Sheet export (only if asked)

If the user wants a spreadsheet too: a **Sheets artifact** (if listed) or `.xlsx` via openpyxl, with two tabs `Facilities` and `Doctors` using the fields above. Header rows light teal, freeze column A, status as a dropdown, fit columns.

## Step 7: Report back (short, Roman Urdu + English)

- One line on the Lead Console (the artifact card carries the link).
- Total facilities by type; how many have a phone; how many doctors found and how many have a contact number.
- Which websites couldn't be opened / hospitals where doctors couldn't be confirmed.
- Calling tips: call reception first and ask for the eye department / OT in-charge / purchase department; best time usually 10 am–1 pm on weekdays (OPD hours), doctors often reachable at private clinics in the evening (5–9 pm); keep a 20-second intro ready (who you are, which products, ask for a meeting/demo).
- Offer next step: a call script + WhatsApp intro message for Zenith Surgical.
- On later requests ("aaj kis ko call karun?", "pipeline kaisi hai?"), read the console's db (`db_list` / `db_query` on `crm` and `crm_doctors`) and answer from it: follow-ups due, interested leads, not yet called. To add a new area, merge the new facilities into the same console (dedupe by id) instead of making a new page, unless the user asks for a separate one.
- End with a "Sources:" list.

## Rules
- Only publicly listed professional/business contact info. No scraping behind logins, no personal data beyond what the doctor publishes professionally.
- Never invent phones, names, qualifications or websites.
- If no location is given, ask for it (Maps pin link, `lat, lng`, or area name) and the radius.
## Bundled files (when installed from the repo)
- `scripts/filter_leads.py`: parse saved Places results (+ `manual.json`), filter to radius or route corridor, dedupe, classify → `base.json`.
- `scripts/build_console.py`: inject `leads.json` into `assets/console_template.html` → `index.html` (title/headline via flags).
- `assets/import_template.csv`: the headings the console's Import button expects.
