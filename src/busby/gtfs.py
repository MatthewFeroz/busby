from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from busby.holidays import HolidayServiceError, holiday_service

DEFAULT_SOURCE_URL = "https://www.njtransit.com/bus_data.zip"
DEFAULT_STOP_CODE = "11323"
DEFAULT_STOP_NAME = "PATERSON AVE AT MOZART ST"
DEFAULT_ROUTES = ("160", "163", "164")
DEFAULT_DIRECTION_ID = "0"
DEFAULT_TIMEZONE = "America/New_York"
INDEX_FILENAME = "schedule.json"
ZIP_FILENAME = "bus_data.zip"
INDEX_VERSION = 1
WEEKEND_LEVELS = {"Saturday": 5, "Sunday": 6}


class BusbyError(RuntimeError):
    """An expected, user-facing Busby failure."""


def cache_directory(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    if configured := os.environ.get("BUSBY_CACHE_DIR"):
        return Path(configured).expanduser()
    if xdg_cache := os.environ.get("XDG_CACHE_HOME"):
        return Path(xdg_cache).expanduser() / "busby"
    return Path.home() / ".cache" / "busby"


def _csv_rows(archive: zipfile.ZipFile, filename: str) -> Iterable[dict[str, str]]:
    try:
        binary = archive.open(filename)
    except KeyError as exc:
        raise BusbyError(f"GTFS feed is missing required file {filename}") from exc
    with binary, io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as text:
        yield from csv.DictReader(text)


def _optional_csv_rows(
    archive: zipfile.ZipFile, filename: str
) -> Iterable[dict[str, str]]:
    if filename not in archive.namelist():
        return ()
    return _csv_rows(archive, filename)


def _download(url: str, destination: Path, timeout_seconds: int = 90) -> None:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Busby/0.1 (personal Raspberry Pi transit display)",
            "Accept": "application/zip,application/octet-stream;q=0.9,*/*;q=0.1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            with destination.open("wb") as output:
                shutil.copyfileobj(response, output)
    except Exception as exc:
        raise BusbyError(f"Unable to download NJ Transit GTFS feed: {exc}") from exc


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _select_stop(archive: zipfile.ZipFile, stop_code: str) -> dict[str, str]:
    matches = [
        row
        for row in _csv_rows(archive, "stops.txt")
        if row.get("stop_code", "").strip() == stop_code
    ]
    if not matches:
        raise BusbyError(f"Stop code {stop_code} was not found in stops.txt")
    exact = [
        row
        for row in matches
        if row.get("stop_name", "").strip().upper() == DEFAULT_STOP_NAME
    ]
    if len(exact) == 1:
        return exact[0]
    if len(matches) == 1:
        return matches[0]
    names = ", ".join(sorted(row.get("stop_name", "") for row in matches))
    raise BusbyError(f"Stop code {stop_code} is ambiguous: {names}")


def build_index(
    zip_path: Path,
    *,
    source_url: str = DEFAULT_SOURCE_URL,
    stop_code: str = DEFAULT_STOP_CODE,
    routes: Iterable[str] = DEFAULT_ROUTES,
    direction_id: str = DEFAULT_DIRECTION_ID,
    downloaded_at: datetime | None = None,
) -> dict[str, Any]:
    wanted_routes = frozenset(str(route) for route in routes)
    downloaded_at = downloaded_at or datetime.now(timezone.utc)

    try:
        archive = zipfile.ZipFile(zip_path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise BusbyError(f"Downloaded GTFS file is not a valid ZIP archive: {exc}") from exc

    with archive:
        corrupt_member = archive.testzip()
        if corrupt_member:
            raise BusbyError(f"Downloaded GTFS ZIP has a corrupt member: {corrupt_member}")

        stop = _select_stop(archive, stop_code)
        gtfs_stop_id = stop["stop_id"].strip()

        route_by_id: dict[str, str] = {}
        for row in _csv_rows(archive, "routes.txt"):
            short_name = row.get("route_short_name", "").strip()
            if short_name in wanted_routes:
                route_by_id[row["route_id"].strip()] = short_name
        missing_routes = wanted_routes.difference(route_by_id.values())
        if missing_routes:
            raise BusbyError(
                "GTFS feed is missing configured routes: "
                + ", ".join(sorted(missing_routes))
            )

        trips: dict[str, dict[str, str]] = {}
        for row in _csv_rows(archive, "trips.txt"):
            route_id = row.get("route_id", "").strip()
            headsign = row.get("trip_headsign", "").strip()
            if route_id not in route_by_id:
                continue
            if row.get("direction_id", "").strip() != direction_id:
                continue
            if "NEW YORK" not in headsign.upper():
                continue
            trip_id = row["trip_id"].strip()
            trips[trip_id] = {
                "trip_id": trip_id,
                "service_id": row["service_id"].strip(),
                "route": route_by_id[route_id],
                "headsign": headsign,
            }

        schedule: list[dict[str, str]] = []
        for row in _csv_rows(archive, "stop_times.txt"):
            trip_id = row.get("trip_id", "").strip()
            if row.get("stop_id", "").strip() != gtfs_stop_id or trip_id not in trips:
                continue
            departure_time = (
                row.get("departure_time", "").strip()
                or row.get("arrival_time", "").strip()
            )
            if not departure_time:
                continue
            item = dict(trips[trip_id])
            item["departure_time"] = departure_time
            item["stop_sequence"] = row.get("stop_sequence", "").strip()
            schedule.append(item)

        if not schedule:
            raise BusbyError(
                f"No configured New York-bound trips serve GTFS stop {gtfs_stop_id}"
            )

        relevant_services = {item["service_id"] for item in schedule}
        calendar = [
            row
            for row in _optional_csv_rows(archive, "calendar.txt")
            if row.get("service_id", "").strip() in relevant_services
        ]
        calendar_dates = [
            row
            for row in _optional_csv_rows(archive, "calendar_dates.txt")
            if row.get("service_id", "").strip() in relevant_services
        ]

    schedule.sort(
        key=lambda item: (
            item["departure_time"],
            item["route"],
            item["trip_id"],
        )
    )
    return {
        "index_version": INDEX_VERSION,
        "source": {
            "url": source_url,
            "downloaded_at": downloaded_at.astimezone(timezone.utc).isoformat(),
            "sha256": _sha256(zip_path),
            "zip_bytes": zip_path.stat().st_size,
        },
        "stop": {
            "gtfs_stop_id": gtfs_stop_id,
            "stop_code": stop.get("stop_code", "").strip(),
            "name": stop.get("stop_name", "").strip(),
            "latitude": stop.get("stop_lat", "").strip(),
            "longitude": stop.get("stop_lon", "").strip(),
        },
        "filters": {
            "routes": sorted(wanted_routes),
            "direction_id": direction_id,
            "direction": "New York",
            "timezone": DEFAULT_TIMEZONE,
        },
        "schedule": schedule,
        "calendar": calendar,
        "calendar_dates": calendar_dates,
    }


def refresh(
    destination: Path,
    *,
    source_url: str = DEFAULT_SOURCE_URL,
) -> dict[str, Any]:
    destination.mkdir(parents=True, exist_ok=True)
    zip_target = destination / ZIP_FILENAME
    index_target = destination / INDEX_FILENAME

    zip_fd, zip_temp_name = tempfile.mkstemp(
        prefix=".bus-data-", suffix=".zip", dir=destination
    )
    os.close(zip_fd)
    index_fd, index_temp_name = tempfile.mkstemp(
        prefix=".schedule-", suffix=".json", dir=destination
    )
    os.close(index_fd)
    zip_temp = Path(zip_temp_name)
    index_temp = Path(index_temp_name)

    try:
        _download(source_url, zip_temp)
        index = build_index(zip_temp, source_url=source_url)
        index["holiday_service"] = _latest_holiday_service(destination)
        with index_temp.open("w", encoding="utf-8") as output:
            json.dump(index, output, indent=2, sort_keys=True)
            output.write("\n")
        os.replace(zip_temp, zip_target)
        os.replace(index_temp, index_target)
        return index
    finally:
        zip_temp.unlink(missing_ok=True)
        index_temp.unlink(missing_ok=True)


def _latest_holiday_service(destination: Path) -> dict[str, dict[str, str]]:
    try:
        return holiday_service(DEFAULT_ROUTES)
    except HolidayServiceError:
        try:
            return load_index(destination).get("holiday_service", {})
        except BusbyError:
            return {}


def write_index(index: dict[str, Any], destination: Path) -> None:
    """Write an index atomically. Primarily useful to tests and import tools."""
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / INDEX_FILENAME
    fd, temp_name = tempfile.mkstemp(prefix=".schedule-", dir=destination)
    os.close(fd)
    temporary = Path(temp_name)
    try:
        with temporary.open("w", encoding="utf-8") as output:
            json.dump(index, output, indent=2, sort_keys=True)
            output.write("\n")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def load_index(destination: Path) -> dict[str, Any]:
    target = destination / INDEX_FILENAME
    try:
        with target.open(encoding="utf-8") as source:
            index = json.load(source)
    except FileNotFoundError as exc:
        raise BusbyError("No schedule cache found. Run `busby refresh` first.") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise BusbyError(f"Unable to read schedule cache: {exc}") from exc
    if index.get("index_version") != INDEX_VERSION:
        raise BusbyError("Schedule cache format changed. Run `busby refresh` again.")
    return index


def cache_age(index: dict[str, Any], now: datetime | None = None) -> timedelta:
    now = now or datetime.now(timezone.utc)
    downloaded_at = datetime.fromisoformat(index["source"]["downloaded_at"])
    return now.astimezone(timezone.utc) - downloaded_at.astimezone(timezone.utc)


def ensure_index(
    destination: Path,
    *,
    source_url: str = DEFAULT_SOURCE_URL,
    max_age: timedelta = timedelta(hours=24),
    force_refresh: bool = False,
) -> tuple[dict[str, Any], bool]:
    try:
        index = load_index(destination)
    except BusbyError:
        return refresh(destination, source_url=source_url), True
    if force_refresh or cache_age(index) > max_age:
        return refresh(destination, source_url=source_url), True
    return index, False


def _parse_gtfs_date(value: str) -> date:
    return datetime.strptime(value, "%Y%m%d").date()


def _parse_gtfs_time(value: str) -> timedelta:
    try:
        hours, minutes, seconds = (int(part) for part in value.split(":"))
    except (TypeError, ValueError) as exc:
        raise BusbyError(f"Invalid GTFS time {value!r}") from exc
    if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
        raise BusbyError(f"Invalid GTFS time {value!r}")
    return timedelta(hours=hours, minutes=minutes, seconds=seconds)


def _service_is_active(index: dict[str, Any], service_id: str, day: date) -> bool:
    active = False
    weekday = day.strftime("%A").lower()
    for row in index.get("calendar", []):
        if row.get("service_id", "").strip() != service_id:
            continue
        if _parse_gtfs_date(row["start_date"]) <= day <= _parse_gtfs_date(
            row["end_date"]
        ):
            active = row.get(weekday, "0").strip() == "1"
        break

    day_value = day.strftime("%Y%m%d")
    for row in index.get("calendar_dates", []):
        if (
            row.get("service_id", "").strip() == service_id
            and row.get("date", "").strip() == day_value
        ):
            exception_type = row.get("exception_type", "").strip()
            if exception_type == "1":
                active = True
            elif exception_type == "2":
                active = False
    return active


def _timetable_day(index: dict[str, Any], route: str, day: date) -> date | None:
    level = index.get("holiday_service", {}).get(day.isoformat(), {}).get(route)
    if level == "No Service":
        return None
    if level not in WEEKEND_LEVELS:
        return day
    upcoming = day + timedelta(days=(WEEKEND_LEVELS[level] - day.weekday()) % 7)
    services = {
        item["service_id"] for item in index["schedule"] if item["route"] == route
    }
    if any(_service_is_active(index, service, upcoming) for service in services):
        return upcoming
    return upcoming - timedelta(days=7)


def holiday_notice(index: dict[str, Any], day: date) -> str | None:
    levels = index.get("holiday_service", {}).get(day.isoformat(), {})
    if set(levels.values()) <= {"Weekday", "Saturday", "Sunday", "No Service"}:
        return None
    return (
        "NJ Transit has a special holiday schedule today. "
        "These times may be wrong; check njtransit.com."
    )


def departures(
    index: dict[str, Any],
    *,
    at: datetime | None = None,
    window_minutes: int = 120,
    limit: int = 8,
) -> list[dict[str, Any]]:
    if window_minutes <= 0:
        raise BusbyError("Departure window must be greater than zero minutes.")
    if limit <= 0:
        raise BusbyError("Departure limit must be greater than zero.")

    zone = ZoneInfo(index["filters"]["timezone"])
    if at is None:
        at = datetime.now(zone)
    elif at.tzinfo is None:
        at = at.replace(tzinfo=zone)
    else:
        at = at.astimezone(zone)
    end = at + timedelta(minutes=window_minutes)

    first_service_day = at.date() - timedelta(days=1)
    last_service_day = end.date()
    service_days = [
        first_service_day + timedelta(days=offset)
        for offset in range((last_service_day - first_service_day).days + 1)
    ]

    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for service_day in service_days:
        midnight = datetime.combine(service_day, time.min, tzinfo=zone)
        timetable_days = {
            route: _timetable_day(index, route, service_day)
            for route in {item["route"] for item in index["schedule"]}
        }
        for item in index["schedule"]:
            service_id = item["service_id"]
            timetable_day = timetable_days[item["route"]]
            if timetable_day is None or not _service_is_active(
                index, service_id, timetable_day
            ):
                continue
            departure = midnight + _parse_gtfs_time(item["departure_time"])
            if departure < at or departure > end:
                continue
            identity = (item["trip_id"], departure.isoformat())
            if identity in seen:
                continue
            seen.add(identity)
            seconds_until = max(0, int((departure - at).total_seconds()))
            results.append(
                {
                    "route": item["route"],
                    "destination": item["headsign"],
                    "departure": departure.isoformat(),
                    "minutes_until": seconds_until // 60,
                    "trip_id": item["trip_id"],
                    "service_id": service_id,
                    "service_date": service_day.isoformat(),
                    "source": "scheduled",
                }
            )

    results.sort(key=lambda item: (item["departure"], item["route"], item["trip_id"]))
    return results[:limit]

