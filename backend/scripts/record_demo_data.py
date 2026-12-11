"""Record real API responses for the backend's demo mode.

Run from the backend folder (it reads the API keys from backend/.env):

    .venv/Scripts/python.exe scripts/record_demo_data.py --airports EIDW,EGLL,OMDB,KJFK

For each airport this makes 3 AeroDataBox calls (airport details, then the schedule in two 12-hour halves,
the longest window AeroDataBox allows). Airline logos are then looked up once per airline name not already
recorded. Everything is written to backend/demo_data/. Re-running replaces the airports named and keeps others.
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import HTTPException

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from config import settings  # noqa: E402
from services.network import get_airline_logo, get_airport_data  # noqa: E402

DEMO_DATA_DIR = BACKEND_DIR / "demo_data"

# pause between AeroDataBox calls, which rate-limits bursts (429)
AERODATABOX_PAUSE_SECONDS = 1.5
LOGO_PAUSE_SECONDS = 0.3
RETRIES = 3


async def with_retries(description: str, call):
    for attempt in range(1, RETRIES + 1):
        try:
            return await call()
        except HTTPException as e:
            # 429 = rate limited; 502 is what the schedule call reports for any provider error, including a 429
            if e.status_code in (429, 502) and attempt < RETRIES:
                wait = 3 * attempt
                print(f"  {description}: HTTP {e.status_code} ({e.detail}), retrying in {wait}s")
                await asyncio.sleep(wait)
                continue
            raise


# same request as services/network.py getScheduledFlights, but the raw JSON is kept: that function returns
# AirportScheduleResponse, which drops fields demo mode needs (the other airport's location, country and time zone,
# the aircraft's position)
SCHEDULE_PARAMS = {
    "withLeg": "true",
    "withCancelled": "true",
    "withCodeshared": "true",
    "withCargo": "true",
    "withPrivate": "true",
    "withLocation": "true",
}


async def fetch_schedule_half(client: httpx.AsyncClient, icao: str, start: str, end: str) -> dict:
    headers = {"X-RapidAPI-Key": settings.RAPID_API_KEY, "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"}
    response = await client.get(f"{settings.FLIGHTS_API_URL}{icao}/{start}/{end}", headers=headers, params=SCHEDULE_PARAMS)
    # raised as HTTPException so with_retries can retry rate limits and provider errors
    if response.status_code == 429:
        raise HTTPException(status_code=429, detail="rate limited")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"provider returned HTTP {response.status_code}")
    return response.json()


def movement_key(flight: dict, own_side: str) -> tuple:
    scheduled = ((flight.get(own_side) or {}).get("scheduledTime") or {}).get("utc")
    return (flight.get("number"), scheduled)


def merge_halves(halves: list[dict]) -> dict:
    merged = {"arrivals": [], "departures": []}
    for direction, own_side in (("arrivals", "arrival"), ("departures", "departure")):
        seen = set()
        for half in halves:
            for flight in half.get(direction, []):
                key = movement_key(flight, own_side)
                if key in seen:
                    continue
                seen.add(key)
                merged[direction].append(flight)
    return merged


async def record_airport(client: httpx.AsyncClient, icao: str) -> tuple[dict, dict]:
    print(f"{icao}: airport details")
    details = await with_retries(f"{icao} details", lambda: get_airport_data(client, icao))
    details_json = details.model_dump(mode="json")

    # the schedule covers the airport's whole local day, in two 12-hour halves
    local_date = details.currentTime.time.local[:10]
    halves = []
    for start, end in ((f"{local_date}T00:00", f"{local_date}T11:59"), (f"{local_date}T12:00", f"{local_date}T23:59")):
        await asyncio.sleep(AERODATABOX_PAUSE_SECONDS)
        print(f"{icao}: schedule {start} - {end}")
        halves.append(await with_retries(f"{icao} schedule", lambda s=start, e=end: fetch_schedule_half(client, icao, s, e)))

    schedule = merge_halves(halves)
    schedule["recordedDate"] = local_date
    print(f"{icao}: {len(schedule['arrivals'])} arrivals, {len(schedule['departures'])} departures on {local_date}")
    return details_json, schedule


async def main(airports: list[str]) -> None:
    (DEMO_DATA_DIR / "airports").mkdir(parents=True, exist_ok=True)
    (DEMO_DATA_DIR / "schedules").mkdir(parents=True, exist_ok=True)

    logos_path = DEMO_DATA_DIR / "logos.json"
    logos: dict[str, str] = json.loads(logos_path.read_text(encoding="utf-8")) if logos_path.exists() else {}

    meta_path = DEMO_DATA_DIR / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {"airports": {}}

    airline_names: set[str] = set()

    async with httpx.AsyncClient(timeout=20.0) as client:
        for index, icao in enumerate(airports):
            if index:
                await asyncio.sleep(AERODATABOX_PAUSE_SECONDS)
            details, schedule = await record_airport(client, icao)

            (DEMO_DATA_DIR / "airports" / f"{icao}.json").write_text(json.dumps(details, indent=1), encoding="utf-8")
            (DEMO_DATA_DIR / "schedules" / f"{icao}.json").write_text(json.dumps(schedule), encoding="utf-8")
            meta["airports"][icao] = {
                "recordedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "recordedDate": schedule["recordedDate"],
            }

            for flight in schedule["arrivals"] + schedule["departures"]:
                name = ((flight.get("airline") or {}).get("name") or "").strip()
                if name:
                    airline_names.add(name)

        missing = sorted(name for name in airline_names if name not in logos)
        print(f"logos: {len(missing)} airlines to look up ({len(airline_names) - len(missing)} already recorded)")
        for name in missing:
            logos[name] = await get_airline_logo(client, name)
            await asyncio.sleep(LOGO_PAUSE_SECONDS)

    logos_path.write_text(json.dumps(logos, indent=1, sort_keys=True), encoding="utf-8")
    meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    found = sum(1 for url in logos.values() if url)
    print(f"done: {len(airports)} airports, {found}/{len(logos)} airlines with a logo, saved in {DEMO_DATA_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--airports", required=True, help="comma-separated ICAO codes, e.g. EIDW,EGLL,OMDB,KJFK")
    args = parser.parse_args()
    codes = [code.strip().upper() for code in args.airports.split(",") if code.strip()]
    asyncio.run(main(codes))
