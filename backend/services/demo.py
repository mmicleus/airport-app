"""Demo mode: answers the backend's endpoints from recorded data instead of calling AeroDataBox, API Ninjas
and AirLabs. Turned on with DEMO_MODE=true in backend/.env; the data is written by scripts/record_demo_data.py.

The functions have the same names and signatures as those in services/network.py, so main.py can import
either module. The httpx client parameter is accepted and ignored.

- schedules: the recorded day is moved to the requested dates (whole days, so times of day stay the same),
  and each flight's status is worked out from those times and the current time
- airports: the recorded airports as recorded; any other airport is built from its entry in the schedules
- live positions: simulated along the great-circle route from the flight's departure and arrival times
"""

import copy
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from fastapi import HTTPException

from models import AirLabsFlightResponse, AirportSuggestionsResponse, CompleteAirportInfo

DEMO_DATA_DIR = Path(__file__).resolve().parent.parent / "demo_data"

# (schedule list, the recorded airport's side, the other airport's side)
DIRECTIONS = (("arrivals", "arrival", "departure"), ("departures", "departure", "arrival"))

# AeroDataBox time strings, e.g. "2026-12-09 14:05Z" or "2026-12-09 15:05+01:00"
TIME_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})([ T]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)$")

CANCELED_STATUSES = {"Canceled", "CanceledUncertain"}
DELAY_THRESHOLD = timedelta(minutes=15)
APPROACH_WINDOW = timedelta(minutes=20)

# simulated flight profile
CRUISE_ALTITUDE_M = 11000
CLIMB_MINUTES = 20
DESCENT_MINUTES = 25
# used when one end of a flight has no recorded time
ESTIMATED_SPEED_KMH = 800
ESTIMATED_TAXI_MINUTES = 30
EARTH_RADIUS_KM = 6371.0


# ---------- loading ----------

def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _has_details(airport: dict | None) -> bool:
    return bool(airport and airport.get("icao") and airport.get("location"))


def _scheduled_utc(side: dict | None) -> str | None:
    return ((side or {}).get("scheduledTime") or {}).get("utc")


def _fill_codeshare_airports(schedule: dict) -> None:
    """Codeshare entries often give the other airport without its code, location or times. Copy that side from
    a flight with the same scheduled time at the recorded airport (operating carrier's entry first) that is
    - flown by the same aircraft (registration): exact, and the only clue where the name is just "Unknown"
      (most Schiphol codeshares), or
    - going to an airport with the same name, or the same name plus its IATA code (codeshares say
      "New York JFK" where the operator says "New York").
    Matching on the name alone, without the time, would be ambiguous (London, Milan)."""

    def registration(flight: dict) -> str:
        return ((flight.get("aircraft") or {}).get("reg") or "").strip().upper()

    for direction, own, other in DIRECTIONS:
        flights = schedule.get(direction, [])

        # flights whose other airport is complete, by scheduled time at the recorded airport, operators first
        known: dict[str | None, list[dict]] = {}
        for flight in sorted(flights, key=lambda f: f.get("codeshareStatus") != "IsOperator"):
            if _has_details((flight.get(other) or {}).get("airport")):
                known.setdefault(_scheduled_utc(flight.get(own)), []).append(flight)

        for flight in flights:
            side = flight.get(other) or {}
            if not side.get("airport") or _has_details(side["airport"]):
                continue
            name = (side["airport"].get("name") or "").strip()
            reg = registration(flight)

            candidates = known.get(_scheduled_utc(flight.get(own)), [])
            match = next((c for c in candidates if reg and registration(c) == reg), None)
            if not match and name and name != "Unknown":
                match = next((c for c in candidates
                              if name in (c[other]["airport"].get("name"), f"{c[other]['airport'].get('name')} {c[other]['airport'].get('iata')}")),
                             None)
            if not match:
                # no aircraft assigned yet: same gate at the same time, used only when it is unambiguous
                gate = ((flight.get(own) or {}).get("gate") or "").strip()
                same_gate = [c for c in candidates if gate and ((c.get(own) or {}).get("gate") or "").strip() == gate]
                if len({c[other]["airport"]["icao"] for c in same_gate}) == 1:
                    match = same_gate[0]
            if match:
                flight[other] = copy.deepcopy(match[other])


def _normalise_flight_number(number: str) -> str:
    return re.sub(r"\s+", "", number or "").upper()


if not (DEMO_DATA_DIR / "meta.json").exists():
    raise RuntimeError(
        f"DEMO_MODE is on, but {DEMO_DATA_DIR} has no recorded data. "
        "Run scripts/record_demo_data.py --airports EIDW,... from the backend folder first."
    )

_meta = _load_json(DEMO_DATA_DIR / "meta.json")
_airports: dict[str, dict] = {}
_schedules: dict[str, dict] = {}
for _icao in _meta.get("airports", {}):
    _airports[_icao] = _load_json(DEMO_DATA_DIR / "airports" / f"{_icao}.json")
    _schedules[_icao] = _load_json(DEMO_DATA_DIR / "schedules" / f"{_icao}.json")
    _fill_codeshare_airports(_schedules[_icao])

_logos_path = DEMO_DATA_DIR / "logos.json"
_logos: dict[str, str] = _load_json(_logos_path) if _logos_path.exists() else {}

# every other airport that appears with full details in the schedules, by ICAO
_other_airports: dict[str, dict] = {}
# every recorded flight by number: (recorded airport, direction, flight)
_flights_by_number: dict[str, list[tuple[str, str, dict]]] = {}
for _icao, _schedule in _schedules.items():
    for _direction, _own, _other in DIRECTIONS:
        for _flight in _schedule.get(_direction, []):
            _airport = (_flight.get(_other) or {}).get("airport")
            if _has_details(_airport):
                _other_airports.setdefault(_airport["icao"].upper(), _airport)
            _flights_by_number.setdefault(_normalise_flight_number(_flight.get("number")), []).append(
                (_icao, _direction, _flight))

print(f"DEMO MODE: serving recorded data for {', '.join(_airports) or 'no airports'} from {DEMO_DATA_DIR}")


# ---------- time helpers ----------

def _shift_text(value: str, days: int) -> str:
    match = TIME_PATTERN.match(value)
    if not match:
        return value
    return (date.fromisoformat(match.group(1)) + timedelta(days=days)).isoformat() + match.group(2)


def _shift_times(node, days: int):
    if isinstance(node, dict):
        return {key: _shift_times(value, days) for key, value in node.items()}
    if isinstance(node, list):
        return [_shift_times(value, days) for value in node]
    if isinstance(node, str):
        return _shift_text(node, days)
    return node


def _parse_instant(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace(" ", "T").replace("Z", "+00:00"))
    except ValueError:
        return None


def _movement_time(side: dict | None) -> datetime | None:
    """when the movement happens: the actual runway (takeoff/landing) time if known, then the revised time,
    then the scheduled time"""
    side = side or {}
    return (_parse_instant((side.get("runwayTime") or {}).get("utc"))
            or _parse_instant((side.get("revisedTime") or {}).get("utc"))
            or _parse_instant((side.get("scheduledTime") or {}).get("utc")))


def _drop_future_runway_times(flight: dict, now: datetime) -> None:
    """a runway time is an actual takeoff/landing; once the recorded day is moved, one that lies in the
    future hasn't happened yet, and would make the frontend treat a grounded flight as airborne"""
    for side_name in ("departure", "arrival"):
        side = flight.get(side_name) or {}
        runway = _parse_instant((side.get("runwayTime") or {}).get("utc"))
        if runway and runway > now:
            side.pop("runwayTime", None)


def _current_time(time_zone: str) -> dict:
    try:
        zone = ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError, ValueError):
        zone = timezone.utc
    now = datetime.now(timezone.utc)
    local = now.astimezone(zone)
    offset = local.strftime("%z")
    return {
        "time": {"utc": now.strftime("%Y-%m-%d %H:%MZ"), "local": local.strftime("%Y-%m-%d %H:%M") + f"{offset[:3]}:{offset[3:]}"},
        "timeZoneId": time_zone,
    }


# ---------- schedules ----------

def _status_now(flight: dict, direction: str, now: datetime) -> str:
    if flight.get("status") in CANCELED_STATUSES:
        return flight["status"]

    departure = _movement_time(flight.get("departure"))
    arrival = _movement_time(flight.get("arrival"))

    if direction == "departures":
        if departure and now >= departure:
            return "Departed"
    else:
        if arrival and now >= arrival:
            return "Arrived"
        if arrival and now >= arrival - APPROACH_WINDOW:
            return "Approaching"
        if departure and now >= departure:
            return "EnRoute"

    own = flight.get("departure" if direction == "departures" else "arrival") or {}
    scheduled = _parse_instant(_scheduled_utc(own))
    revised = _movement_time(own)
    if scheduled and revised and revised - scheduled >= DELAY_THRESHOLD:
        return "Delayed"
    return "Expected"


async def getScheduledFlights(client: httpx.AsyncClient, icao: str, startingTime: str, endingTime: str):
    schedule = _schedules.get(icao.upper())
    if not schedule:
        raise HTTPException(status_code=404, detail=f"No demo schedule recorded for {icao}")

    # the window is in the airport's local time, like AeroDataBox's
    start = datetime.strptime(startingTime, "%Y-%m-%dT%H:%M")
    end = datetime.strptime(endingTime, "%Y-%m-%dT%H:%M")
    recorded = date.fromisoformat(schedule["recordedDate"])
    now = datetime.now(timezone.utc)

    result = {"arrivals": [], "departures": []}
    # a window can cross midnight: repeat the recorded day on each date it touches
    day = start.date()
    while day <= end.date():
        days = (day - recorded).days
        for direction, own, _ in DIRECTIONS:
            for flight in schedule.get(direction, []):
                local = ((flight.get(own) or {}).get("scheduledTime") or {}).get("local")
                if not local:
                    continue
                wall_time = datetime.fromisoformat(_shift_text(local, days)[:16].replace(" ", "T"))
                if not start <= wall_time <= end:
                    continue

                shifted = dict(flight)
                shifted["departure"] = _shift_times(flight.get("departure"), days)
                shifted["arrival"] = _shift_times(flight.get("arrival"), days)
                _drop_future_runway_times(shifted, now)
                shifted["status"] = _status_now(shifted, direction, now)
                result[direction].append(shifted)
        day += timedelta(days=1)

    return result


# ---------- airports ----------

def _airport_from_schedule(airport: dict) -> dict:
    lat, lon = airport["location"]["lat"], airport["location"]["lon"]
    country = (airport.get("countryCode") or "").upper()
    name = airport.get("name") or airport["icao"]
    zero = {"feet": 0.0, "km": 0.0, "meter": 0.0, "mile": 0.0, "nm": 0.0}
    return {
        "icao": airport["icao"],
        "iata": airport.get("iata") or "",
        "shortName": airport.get("shortName") or name,
        "fullName": name,
        "municipalityName": airport.get("municipalityName") or name,
        "location": {"lat": lat, "lon": lon},
        # schedules carry neither elevation nor country and continent names
        "elevation": zero,
        "country": {"code": country, "name": country or "Unknown"},
        "continent": {"code": "", "name": "Unknown"},
        "timeZone": airport.get("timeZone") or "UTC",
        "urls": {
            "webSite": "",
            "wikipedia": "",
            "googleMaps": f"https://www.google.com/maps/@{lat},{lon},14z",
            "flightRadar": f"https://www.flightradar24.com/{lat:.2f},{lon:.2f}/14",
        },
    }


async def get_airport_data(client: httpx.AsyncClient, icao: str) -> CompleteAirportInfo:
    key = icao.strip().upper()
    if key in _airports:
        info = copy.deepcopy(_airports[key])
    elif key in _other_airports:
        info = _airport_from_schedule(_other_airports[key])
    else:
        raise HTTPException(status_code=404, detail=f"Airport {icao} is not in the demo data")

    info["currentTime"] = _current_time(info["timeZone"])
    return CompleteAirportInfo.model_validate(info)


async def get_airport_suggestions(client: httpx.AsyncClient, name: str) -> AirportSuggestionsResponse:
    # only recorded airports have schedules, so only they can be selected
    term = name.strip().lower()
    items = []
    for info in _airports.values():
        searchable = (info.get("icao"), info.get("iata"), info.get("fullName"), info.get("shortName"), info.get("municipalityName"))
        if term and any(term in (value or "").lower() for value in searchable):
            items.append({
                "countryCode": info["country"]["code"],
                "iata": info["iata"],
                "icao": info["icao"],
                "localCode": None,
                "location": info["location"],
                "municipalityName": info["municipalityName"],
                "name": info["fullName"],
                "shortName": info["shortName"],
            })
    return AirportSuggestionsResponse.model_validate({"items": items, "searchBy": name})


async def get_airline_logo(client: httpx.AsyncClient, airline_name: str) -> str:
    return _logos.get(airline_name.strip(), "")


# ---------- simulated live positions ----------

def _point(airport: dict) -> tuple[float, float]:
    return airport["location"]["lat"], airport["location"]["lon"]


def _distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, h)))


def _along_great_circle(a: tuple[float, float], b: tuple[float, float], fraction: float) -> tuple[float, float]:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    angle = _distance_km(a, b) / EARTH_RADIUS_KM
    if angle < 1e-9:
        return a
    w1 = math.sin((1 - fraction) * angle) / math.sin(angle)
    w2 = math.sin(fraction * angle) / math.sin(angle)
    x = w1 * math.cos(lat1) * math.cos(lon1) + w2 * math.cos(lat2) * math.cos(lon2)
    y = w1 * math.cos(lat1) * math.sin(lon1) + w2 * math.cos(lat2) * math.sin(lon2)
    z = w1 * math.sin(lat1) + w2 * math.sin(lat2)
    return math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))


def _bearing(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    y = math.sin(lon2 - lon1) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lon2 - lon1)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def _route(recorded_icao: str, direction: str, flight: dict) -> tuple[dict, dict] | None:
    """(departure airport, arrival airport), both with ICAO and location, or None"""
    own = _airports[recorded_icao]
    other_side = "departure" if direction == "arrivals" else "arrival"
    other = (flight.get(other_side) or {}).get("airport")
    if not _has_details(other):
        return None
    return (other, own) if direction == "arrivals" else (own, other)


def _flight_times(flight: dict, route: tuple[dict, dict]) -> tuple[datetime, datetime] | None:
    """departure and arrival instants on the recorded day; one missing end is estimated from the distance"""
    departure = _movement_time(flight.get("departure"))
    arrival = _movement_time(flight.get("arrival"))
    if not departure and not arrival:
        return None

    duration = timedelta(minutes=_distance_km(_point(route[0]), _point(route[1])) / ESTIMATED_SPEED_KMH * 60 + ESTIMATED_TAXI_MINUTES)
    departure = departure or arrival - duration
    arrival = arrival or departure + duration
    if arrival <= departure:
        return None
    return departure, arrival


async def get_flight_data(client: httpx.AsyncClient, iata: str) -> AirLabsFlightResponse:
    number = _normalise_flight_number(iata)

    now = datetime.now(timezone.utc)
    for recorded_icao, direction, flight in _flights_by_number.get(number, []):
        route = _route(recorded_icao, direction, flight)
        times = _flight_times(flight, route) if route else None
        if not times:
            continue

        # the recorded day repeats every day; overnight flights may belong to yesterday's or tomorrow's copy
        recorded = date.fromisoformat(_schedules[recorded_icao]["recordedDate"])
        for offset in (-1, 0, 1):
            shift = timedelta(days=(now.date() - recorded).days + offset)
            departure, arrival = times[0] + shift, times[1] + shift
            if not departure <= now < arrival:
                continue

            start, end = _point(route[0]), _point(route[1])
            progress = (now - departure) / (arrival - departure)
            lat, lng = _along_great_circle(start, end, progress)
            elapsed_min = (now - departure).total_seconds() / 60
            remaining_min = (arrival - now).total_seconds() / 60
            altitude = CRUISE_ALTITUDE_M * max(0.0, min(1.0, elapsed_min / CLIMB_MINUTES, remaining_min / DESCENT_MINUTES))

            return AirLabsFlightResponse.model_validate({"response": {
                "lat": round(lat, 5),
                "lng": round(lng, 5),
                "alt": round(altitude),
                "dir": round(_bearing((lat, lng), end)),
                "flight_iata": number,
                "dep_icao": route[0]["icao"],
                "arr_icao": route[1]["icao"],
                "status": "en-route",
            }})

    return AirLabsFlightResponse.model_validate({"error": {"message": f"No live position for flight {iata} (demo mode)"}})
