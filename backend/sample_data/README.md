# California food-service demo data

**Attendance and visitors are entirely synthetic.** Organization names, locations
and selected recurring food-service schedules are based on the public sources
below. The data is not evidence of these organizations' attendance, impact,
capacity, service eligibility, or endorsement.

## Contents

| File | Purpose |
|---|---|
| [official_sites.json](official_sites.json) | Ten real California sites, source URLs, selected service intervals and known exceptions |
| [dataset.json](dataset.json) | Complete loadable bundle: sites, visitors, closed daily sessions and historical visits |
| [sites.csv](sites.csv) | Sites and provenance |
| [schedules.csv](schedules.csv) | Monday=0 through Sunday=6; America/Los_Angeles local service times |
| [registered_visitors.csv](registered_visitors.csv) | 400 fictional registered visitors, 40 per site, with no personal emails |
| [sessions.csv](sessions.csv) | 514 historical daily site sessions |
| [visits.csv](visits.csv) | 11,484 synthetic attendance transactions |
| [generate.py](generate.py) | Reproducible generator; no network access or database writes |

The supplied bundle was generated as of **December 24, 2026**. It covers 90 local
service days from **September 25 through December 23, 2026**. Its complete **UTC
reporting range is September 25 through December 24, 2026** because late California
service times can fall on the following UTC day.

Every exported CSV row carries `demo_dataset=ca-food-demo-v1`. Loaded sites retain
the same database attribute and receive a `[DEMO CA]` name prefix. Visitor names
begin `[DEMO]`. Visits and sessions belong exclusively to those tagged demo sites.

## Sources

Public recurring schedules were checked December 24, 2026. Only the selected
food-service interval is modeled; this is not a complete operating-hours directory.

| Site | City | Modeled service | Source |
|---|---|---|---|
| St. Anthony's Dining Room | San Francisco | Weekday dine-in lunch, 10:00–13:30 | [Operator](https://www.stanthonysf.org/services/dining-room/) · [Service directory](https://www.sfserviceguide.org/services/305) |
| St. Francis Catholic Kitchen | Santa Cruz | Weekday lunch, 12:00–13:00 | [Operator](https://stfrancissoupkitchen.org/soup-kitchen/) |
| Loaves & Fishes Dining Room | Sacramento | Weekdays 11:30–13:00; weekends 11:00–12:30 | [Community resource directory](https://www.icarol.info/ResourceView2.aspx?org=2264&agencynum=4092936) |
| Father Joe's Villages Franklin Antonio Public Lunch | San Diego | Monday–Saturday 11:00–12:30; Sunday 09:30–11:30 | [Operator](https://my.neighbor.org/get-help/) |
| St. Vincent de Paul Dining Room | Oakland | Tuesday–Saturday lunch, 10:45–12:45 | [City directory](https://www.oaklandca.gov/Community/Food-Services/Food-Distribution-in-Oakland) · [Operator](https://www.svdp-alameda.org/resources.html) |
| SLO Food Bank Pantry | San Luis Obispo | Monday/Wednesday/Friday 12:00–17:00 | [Operator locator](https://www.slofoodbank.org/en/food-locator/) · [Address](https://www.slofoodbank.org/en/contact/) |
| Immanuel Presbyterian Church Food Pantry | Los Angeles | Wednesday/Friday 09:00–12:00 | [Operator](https://www.immanuelpres.org/food-pantry-services) |
| Catholic Charities Christ the King Community Market | San Jose | Friday 16:00–17:30 | [Operator](https://www.ccscc.org/free-food-distribution) |
| Good News Rescue Mission Dining Hall | Redding | Friday grocery giveaway, 08:00–10:00 | [Operator](https://gnrm.org/services/food-services/) · [Address directory](https://www.icarol.info/ResourceView2.aspx?org=2273&agencynum=7155978) |
| The Salvation Army Bakersfield Food Pantry | Bakersfield | Monday–Thursday 13:00–16:00 | [Community resource directory](https://www.icarol.info/ResourceView2.aspx?org=2285&agencynum=5643210) |

St. Anthony's operator describes seven-day service, but the service directory
specifies weekday dine-in hours; weekends are deliberately omitted instead of
inventing a schedule. Good News grocery distribution can finish earlier when
supplies run out. Known SLO holiday closures and Catholic Charities' December
23, 2026–January 4, 2027 closure are excluded by the generator. Other holiday
exceptions, eligibility rules and real-world monthly household limits are not
simulated. Confirm hours directly before using any site information operationally.

## Load, report and clear

1. Apply [database migration 002](../../db/migrations/002_demo_dataset.sql), then
   deploy the updated API and UI. For local SQLite run `python -m app.local_init`.
2. Sign in as a system administrator and use **Load demo data** in the workspace.
   Loading is explicit, never automatic on startup or deployment.
3. Open Reports and use the displayed UTC date range to see all 11,484 demo visits,
   daily trends, site rollups, and 400 distinct registered visitors.
4. Use **Clear demo data** and confirm the warning when finished.

The API exposes admin-only `GET /api/demo`, `POST /api/demo/load`, and
`POST /api/demo/clear` with `{"confirmation":"CLEAR DEMO DATA"}`.
Loading twice returns 409 until the existing bundle is cleared. All historical
demo sessions are closed and random kiosk URLs are generated at load time.

**Clear permanently deletes only sites whose stored `demo_dataset` equals this
bundle ID and their related schedules, assignments, events, visitors, sessions and
visits.** Untagged sites (even similarly named ones) and all staff accounts are
preserved. Renaming or archiving a demo site does not remove its marker. Any new
visitors or visits added to a tagged demo site are also demo data and are removed
when it is cleared; do not mix production data into demo sites.

The reporting table is capped at 1,000 detailed rows, while totals and charts
include the complete dataset. Generated activity varies across sites, weekdays
and time, and always stays inside each selected local service interval. A visitor
appears at most once per daily site session.

## Regenerate

From the repository root:

```powershell
.\.venv\Scripts\python.exe backend\sample_data\generate.py --as-of 2026-12-24
```

Omit `--as-of` to generate the previous 90 local days relative to today.
The random seed is fixed; the same reference date and source file produce the
same attendance. Review source freshness/closures first. Regeneration overwrites
the JSON/CSV sample files, not database records; clear and reload explicitly to
replace the loaded bundle.
