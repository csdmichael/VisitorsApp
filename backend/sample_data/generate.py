"""Generate reproducible synthetic attendance; organization facts are separately sourced."""

import argparse
import csv
import json
import random
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DATASET_ID = "ca-food-demo-v1"
DIRECTORY = Path(__file__).parent


def generate(as_of: date):
    sites = json.loads((DIRECTORY / "official_sites.json").read_text(encoding="utf-8"))
    if len(sites) != 10:
        raise ValueError("Exactly 10 sourced California sites are required")
    randomizer = random.Random(20261224)
    visitors, sessions, visits = [], [], []
    start, end = as_of - timedelta(days=90), as_of - timedelta(days=1)
    for number, site in enumerate(sites, 1):
        key = f"CA{number:02d}"
        site["key"] = key
        site["demo_dataset"] = DATASET_ID
        keys = []
        for index in range(1, 41):
            visitor_key = f"{key}-{index:03d}"
            keys.append(visitor_key)
            visitors.append(
                {
                    "key": visitor_key,
                    "site_key": key,
                    "name": f"[DEMO] Visitor {visitor_key}",
                    "email": None,
                    "demo_dataset": DATASET_ID,
                }
            )
        hours = {schedule["day_of_week"]: schedule for schedule in site["schedules"]}
        for offset in range(90):
            day = start + timedelta(days=offset)
            if day.weekday() not in hours:
                continue
            if any(
                date.fromisoformat(c["start"]) <= day <= date.fromisoformat(c["end"]) for c in site.get("closures", [])
            ):
                continue
            session_key = f"{key}-{day.isoformat()}"
            sessions.append({"key": session_key, "site_key": key, "day": day.isoformat(), "demo_dataset": DATASET_ID})
            schedule = hours[day.weekday()]
            begins = datetime.combine(day, time.fromisoformat(schedule["start_at"]), ZoneInfo(site["time_zone"]))
            ends = datetime.combine(day, time.fromisoformat(schedule["end_at"]), ZoneInfo(site["time_zone"]))
            seconds = int((ends - begins).total_seconds())
            if seconds < 1:
                raise ValueError(f"Invalid service interval: {site['name']}")
            count = max(8, min(36, 10 + number + day.weekday() + offset // 20 + randomizer.randrange(8)))
            for visitor_key in randomizer.sample(keys, count):
                timestamp = begins + timedelta(seconds=randomizer.randrange(seconds))
                visits.append(
                    {
                        "visitor_key": visitor_key,
                        "session_key": session_key,
                        "timestamp": timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                        "demo_dataset": DATASET_ID,
                    }
                )
    visits.sort(key=lambda visit: visit["timestamp"])
    dataset = {
        "dataset_id": DATASET_ID,
        "generated_on": as_of.isoformat(),
        "start": visits[0]["timestamp"][:10],
        "end": visits[-1]["timestamp"][:10],
        "local_start": start.isoformat(),
        "local_end": end.isoformat(),
        "notice": "Synthetic attendance only. Real organization addresses and published service hours are sourced; "
        "no real visitor, attendance or organization-performance data is included.",
        "sites": sites,
        "visitors": visitors,
        "sessions": sessions,
        "visits": visits,
    }
    (DIRECTORY / "dataset.json").write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    write_csv(
        "sites.csv",
        [
            {
                k: s[k]
                for k in ("key", "demo_dataset", "name", "address", "city", "state", "zip", "time_zone", "source_url")
            }
            for s in sites
        ],
    )
    write_csv(
        "schedules.csv",
        [{"site_key": s["key"], "demo_dataset": DATASET_ID, **schedule} for s in sites for schedule in s["schedules"]],
    )
    for filename, rows in (("registered_visitors.csv", visitors), ("sessions.csv", sessions), ("visits.csv", visits)):
        write_csv(filename, rows)
    print(
        f"Generated {len(sites)} sites, {len(visitors)} visitors, {len(sessions)} daily sessions, "
        f"{len(visits)} visits: {start} through {end}"
    )
    return dataset


def write_csv(filename, rows):
    with (DIRECTORY / filename).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    generate(parser.parse_args().as_of)
