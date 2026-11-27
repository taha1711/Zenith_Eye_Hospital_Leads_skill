# Zenith_Eye_Hospital_Leads_skill

A Claude skill for **Zenith Surgical** (surgical & ophthalmic equipment sales). Give it a place and a radius, or a whole journey, and it finds the eye hospitals, eye clinics and hospitals with an eye department along the way, looks up the eye specialists who work there, and hands back an **interactive Lead Console** the sales team calls from.

Each lead comes with:

- phone numbers (each one labelled: reception, eye dept, doctor's clinic or booking platform)
- address, latitude/longitude and a shareable Google Maps link
- distance (from the pin, or km along the route and km off the road)
- eye doctors: name, qualifications, specialty, timings, published number, source link
- a sales status, follow-up date, notes and call log

## Usage (in Claude)

Point mode:

> 33.5955, 73.0528, radius 5 km

Route / corridor mode:

> I'm travelling from Rawalpindi Saddar to Al Qadir Eye Clinic, Gujar Khan. Find eye clinics within 3 km of the whole journey.

Claude follows `SKILL.md`: it searches Google Places area by area, filters to the radius or route corridor, checks hospital websites, Oladoc and Marham for eye specialists, and publishes the console.

## The Lead Console

One self-contained HTML page (`assets/console_template.html`):

- route strip (transit-line style): every lead is a dot at its km position, coloured by status
- figures: facilities, with eye doctors, with phone, contacted, interested, follow-ups due
- search, type/status filters, max distance off the road, sorting
- tap a lead: Call, WhatsApp (with a Zenith Surgical intro message), Google Maps, copy location link, website
- status, follow-up date, notes and "Log call", plus a status for each doctor
- **Import sheet** (CSV or Excel) and **Template** buttons to add your own leads
- **Export CSV** of the filtered view

On claude.ai the notes are shared with the team through the artifact database. Self-hosted on your own website, the same file works but notes are saved per device.

## Files

- `SKILL.md`: the instructions Claude follows
- `scripts/filter_leads.py`: collects saved Places results, filters to a radius or route corridor, dedupes, classifies, writes `base.json`
- `scripts/build_console.py`: puts `leads.json` into the template and writes `index.html`
- `assets/console_template.html`: the Lead Console page (`__TITLE__`, `__HEADLINE__`, `__DATA__` placeholders)
- `assets/import_template.csv`: column headings for the console's Import button

```bash
# route mode
python3 scripts/filter_leads.py --route route.json --corridor-km 3 \
  --in /tmp/claude-tool-results --manual manual.json --out base.json
# point mode
python3 scripts/filter_leads.py --lat 33.5955 --lng 73.0528 --radius-km 5 --out base.json

# after adding doctors to make leads.json
python3 scripts/build_console.py --leads leads.json --out index.html \
  --title "Zenith Eye Leads GT Road" --headline "Eye care leads along GT Road"
```

`route.json` is a list of stops along the road: `[{"lat": 33.5955, "lng": 73.0528, "label": "Saddar", "key": true}, ...]` (`key` stops stay labelled on phones; `short` gives a shorter phone label).

Requires Python 3 only (no extra packages).

## Install as a Claude skill

Upload this folder (`SKILL.md`, `scripts/`, `assets/`) as a skill in Claude settings, or keep it in your skills directory.

## Data rules

Only publicly listed, professional contact details are collected. Numbers are never guessed or constructed, and doctor names taken only from reviews are marked "confirm at reception".
