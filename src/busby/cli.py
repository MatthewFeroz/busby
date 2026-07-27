from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from busby import __version__
from busby.focus import DEFAULT_FOCUS_FILE, load_focus_snapshot
from busby.gtfs import (
    DEFAULT_SOURCE_URL,
    BusbyError,
    cache_age,
    cache_directory,
    departures,
    ensure_index,
    load_index,
    refresh,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="busby",
        description=(
            "Scheduled New York-bound NJ Transit arrivals for routes "
            "160, 163, and 164 at Paterson Ave and Mozart St."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--cache-dir",
        help="Cache directory (default: BUSBY_CACHE_DIR or ~/.cache/busby)",
    )
    parser.add_argument(
        "--source-url",
        default=DEFAULT_SOURCE_URL,
        help="NJ Transit GTFS ZIP URL",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    refresh_parser = subparsers.add_parser(
        "refresh", help="Download and index the latest NJ Transit bus schedule"
    )
    refresh_parser.add_argument("--json", action="store_true", help="Emit JSON")

    departures_parser = subparsers.add_parser(
        "departures", help="Show upcoming scheduled departures"
    )
    departures_parser.add_argument(
        "--at",
        help=(
            "Query time in ISO 8601 format; naive values use America/New_York "
            "(example: 2026-07-25T07:30:00)"
        ),
    )
    departures_parser.add_argument(
        "--window",
        type=int,
        default=120,
        metavar="MINUTES",
        help="How far ahead to search (default: 120)",
    )
    departures_parser.add_argument(
        "--limit",
        type=int,
        default=8,
        help="Maximum departures to return (default: 8)",
    )
    departures_parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )
    departures_parser.add_argument(
        "--refresh",
        action="store_true",
        help="Refresh the GTFS cache before querying",
    )
    departures_parser.add_argument(
        "--max-cache-age",
        type=float,
        default=24,
        metavar="HOURS",
        help="Automatically refresh a cache older than this (default: 24)",
    )

    status_parser = subparsers.add_parser(
        "status", help="Describe the local schedule cache"
    )
    status_parser.add_argument("--json", action="store_true", help="Emit JSON")

    focus_parser = subparsers.add_parser(
        "focus", help="Show the latest blocked-site attempt report"
    )
    focus_parser.add_argument(
        "--focus-file",
        default=str(DEFAULT_FOCUS_FILE),
        help=f"Focus snapshot path (default: {DEFAULT_FOCUS_FILE})",
    )
    focus_parser.add_argument("--json", action="store_true", help="Emit JSON")

    serve_parser = subparsers.add_parser(
        "serve", help="Run the local Busby arrival-board display"
    )
    serve_parser.add_argument(
        "--bind",
        default="127.0.0.1",
        help="Address to listen on (default: 127.0.0.1)",
    )
    serve_parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="HTTP port (default: 8080)",
    )
    serve_parser.add_argument(
        "--focus-file",
        default=str(DEFAULT_FOCUS_FILE),
        help=f"Focus snapshot path (default: {DEFAULT_FOCUS_FILE})",
    )
    return parser


def _parse_at(value: str | None) -> datetime | None:
    if value is None:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise BusbyError(f"Invalid --at time {value!r}; use ISO 8601 format.") from exc


def _summary(index: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_url": index["source"]["url"],
        "downloaded_at": index["source"]["downloaded_at"],
        "sha256": index["source"]["sha256"],
        "zip_bytes": index["source"]["zip_bytes"],
        "stop": index["stop"],
        "routes": index["filters"]["routes"],
        "direction": index["filters"]["direction"],
        "timezone": index["filters"]["timezone"],
        "indexed_stop_times": len(index["schedule"]),
        "calendar_rows": len(index.get("calendar", [])),
        "calendar_date_rows": len(index.get("calendar_dates", [])),
    }


def _print_refresh(index: dict[str, Any]) -> None:
    summary = _summary(index)
    stop = summary["stop"]
    print(
        f"Indexed {summary['indexed_stop_times']} scheduled stop times for "
        f"{stop['name']} (stop code {stop['stop_code']}, "
        f"GTFS stop {stop['gtfs_stop_id']})."
    )
    print(f"Routes: {', '.join(summary['routes'])} toward {summary['direction']}")
    print(f"Downloaded: {summary['downloaded_at']}")


def _format_age(delta: timedelta) -> str:
    seconds = max(0, int(delta.total_seconds()))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    return f"{seconds // 3600}h {(seconds % 3600) // 60}m"


def _print_departures(
    index: dict[str, Any], at: datetime, rows: list[dict[str, Any]], refreshed: bool
) -> None:
    stop = index["stop"]
    print(
        f"Busby — {stop['name']} #{stop['stop_code']} → "
        f"{index['filters']['direction']}"
    )
    print(f"As of {at.strftime('%a %b %-d, %-I:%M:%S %p %Z')} · scheduled GTFS")
    if refreshed:
        print("Schedule cache refreshed.")
    print()
    if not rows:
        print("No scheduled departures found in the requested window.")
        return
    print(f"{'ROUTE':<7} {'DEPARTURE':<11} {'IN':>6}  DESTINATION")
    for row in rows:
        departure = datetime.fromisoformat(row["departure"])
        minutes = row["minutes_until"]
        due = "DUE" if minutes == 0 else f"{minutes} min"
        print(
            f"{row['route']:<7} {departure.strftime('%-I:%M %p'):<11} "
            f"{due:>6}  {row['destination']}"
        )


def _departure_payload(
    index: dict[str, Any],
    at: datetime,
    rows: list[dict[str, Any]],
    refreshed: bool,
) -> dict[str, Any]:
    return {
        "as_of": at.isoformat(),
        "data_kind": "scheduled",
        "cache_refreshed": refreshed,
        "stop": index["stop"],
        "filters": index["filters"],
        "departures": rows,
    }


def _print_focus(payload: dict[str, Any]) -> None:
    if not payload.get("available"):
        print(f"Focus report unavailable: {payload['reason']}")
        return
    today = payload["today"]["attempts"]
    period = payload["last_7_days"]["attempts"]
    print(
        f"Today: YouTube {today['youtube']}, "
        f"X/Twitter {today['twitter']}, total {today['total']}"
    )
    print(
        f"Last 7 days: YouTube {period['youtube']}, "
        f"X/Twitter {period['twitter']}, total {period['total']}"
    )
    suffix = " (stale)" if payload.get("stale") else ""
    print(f"Generated: {payload['generated_at']}{suffix}")


def run(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    destination = cache_directory(args.cache_dir)

    if args.command == "refresh":
        index = refresh(destination, source_url=args.source_url)
        if args.json:
            print(json.dumps(_summary(index), indent=2, sort_keys=True))
        else:
            _print_refresh(index)
        return 0

    if args.command == "status":
        index = load_index(destination)
        summary = _summary(index)
        summary["cache_age_seconds"] = int(cache_age(index).total_seconds())
        if args.json:
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            _print_refresh(index)
            print(f"Cache age: {_format_age(cache_age(index))}")
            print(f"Cache directory: {destination}")
        return 0

    if args.command == "focus":
        payload = load_focus_snapshot(args.focus_file)
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            _print_focus(payload)
        return 0

    if args.command == "serve":
        if not 1 <= args.port <= 65535:
            raise BusbyError("--port must be between 1 and 65535.")
        from busby.server import serve

        serve(
            cache_dir=destination,
            focus_file=Path(args.focus_file),
            source_url=args.source_url,
            bind=args.bind,
            port=args.port,
        )
        return 0

    if args.command == "departures":
        if args.max_cache_age <= 0:
            raise BusbyError("--max-cache-age must be greater than zero.")
        index, refreshed = ensure_index(
            destination,
            source_url=args.source_url,
            max_age=timedelta(hours=args.max_cache_age),
            force_refresh=args.refresh,
        )
        zone = ZoneInfo(index["filters"]["timezone"])
        at = _parse_at(args.at)
        if at is None:
            at = datetime.now(zone)
        elif at.tzinfo is None:
            at = at.replace(tzinfo=zone)
        else:
            at = at.astimezone(zone)
        rows = departures(
            index, at=at, window_minutes=args.window, limit=args.limit
        )
        if args.json:
            print(
                json.dumps(
                    _departure_payload(index, at, rows, refreshed),
                    indent=2,
                    sort_keys=True,
                )
            )
        else:
            _print_departures(index, at, rows, refreshed)
        return 0

    raise BusbyError(f"Unknown command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return run(argv)
    except BusbyError as exc:
        print(f"busby: error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("busby: interrupted", file=sys.stderr)
        return 130
