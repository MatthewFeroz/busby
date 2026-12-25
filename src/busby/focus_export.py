from __future__ import annotations

import argparse
import json
import os
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Sequence

from busby.focus import FOCUS_SCHEMA_VERSION


DEFAULT_QUERY_LOG = Path("/opt/AdGuardHome/data/querylog.json")
DEFAULT_OUTPUT = Path("/var/lib/busby/blocked-sites.json")
DEFAULT_STATE = Path("/var/lib/busby/blocked-sites-state.json")
DEFAULT_CLIENT = "100.121.145.55"
DEFAULT_CLIENT_NAME = "iphone182-tailscale"
SERVICES = ("youtube", "twitter")
STATE_VERSION = 1


def _empty_state() -> dict[str, Any]:
    return {
        "state_version": STATE_VERSION,
        "source": {"device": None, "inode": None, "offset": 0},
        "last_event": {},
        "daily": {},
    }


def _load_state(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as source:
            state = json.load(source)
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return _empty_state()
    if state.get("state_version") != STATE_VERSION:
        return _empty_state()
    return state


def _atomic_json_write(path: Path, payload: dict[str, Any], mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        dir=path.parent,
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(payload, output, indent=2, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _daily_bucket(state: dict[str, Any], day: date) -> dict[str, Any]:
    return state["daily"].setdefault(
        day.isoformat(),
        {
            "attempts": {service: 0 for service in SERVICES},
            "raw_queries": {service: 0 for service in SERVICES},
        },
    )


def update_state(
    query_log: Path,
    state: dict[str, Any],
    *,
    client: str,
    quiet_window: timedelta,
    now: datetime,
) -> dict[str, Any]:
    try:
        source_stat = query_log.stat()
    except OSError as exc:
        raise RuntimeError(f"Cannot inspect AdGuard query log {query_log}: {exc}") from exc

    source = state["source"]
    same_file = (
        source.get("device") == source_stat.st_dev
        and source.get("inode") == source_stat.st_ino
        and 0 <= int(source.get("offset", 0)) <= source_stat.st_size
    )
    if not same_file:
        state = _empty_state()
        source = state["source"]

    offset = int(source.get("offset", 0))
    last_events = {
        service: datetime.fromisoformat(timestamp)
        for service, timestamp in state.get("last_event", {}).items()
        if service in SERVICES
    }

    try:
        log = query_log.open("rb")
    except OSError as exc:
        raise RuntimeError(f"Cannot read AdGuard query log {query_log}: {exc}") from exc

    with log:
        log.seek(offset)
        while True:
            line_start = log.tell()
            line = log.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                log.seek(line_start)
                break
            offset = log.tell()
            try:
                record = json.loads(line)
                timestamp = datetime.fromisoformat(record["T"])
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                continue
            if record.get("IP") != client:
                continue

            result = record.get("Result") or {}
            service = result.get("ServiceName")
            if service not in SERVICES or result.get("IsFiltered") is not True:
                continue

            bucket = _daily_bucket(state, timestamp.date())
            bucket["raw_queries"][service] += 1
            previous = last_events.get(service)
            if previous is None or timestamp - previous > quiet_window:
                bucket["attempts"][service] += 1
            last_events[service] = timestamp

    state["source"] = {
        "device": source_stat.st_dev,
        "inode": source_stat.st_ino,
        "offset": offset,
    }
    state["last_event"] = {
        service: timestamp.isoformat()
        for service, timestamp in last_events.items()
    }

    keep_after = now.date() - timedelta(days=120)
    state["daily"] = {
        day: values
        for day, values in state["daily"].items()
        if date.fromisoformat(day) >= keep_after
    }
    return state


def _sum_period(
    state: dict[str, Any],
    report_days: list[date],
    field: str,
) -> dict[str, int]:
    counts = Counter()
    for day in report_days:
        bucket = state["daily"].get(day.isoformat(), {})
        for service in SERVICES:
            counts[service] += int(bucket.get(field, {}).get(service, 0))
    return {
        "youtube": counts["youtube"],
        "twitter": counts["twitter"],
        "total": counts["youtube"] + counts["twitter"],
    }


def build_snapshot(
    state: dict[str, Any],
    *,
    now: datetime,
    client: str,
    client_name: str,
    quiet_window_minutes: int,
) -> dict[str, Any]:
    today = now.date()
    report_days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    daily = []
    for day in report_days:
        attempts = _sum_period(state, [day], "attempts")
        raw_queries = _sum_period(state, [day], "raw_queries")
        daily.append(
            {
                "date": day.isoformat(),
                "attempts": attempts,
                "raw_queries": raw_queries,
            }
        )

    return {
        "schema_version": FOCUS_SCHEMA_VERSION,
        "generated_at": now.isoformat(),
        "client": {"name": client_name, "id": client},
        "method": {
            "quiet_window_minutes": quiet_window_minutes,
            "description": (
                "A new attempt starts after the quiet window between blocked "
                "DNS queries."
            ),
        },
        "today": daily[-1],
        "last_7_days": {
            "start": report_days[0].isoformat(),
            "end": report_days[-1].isoformat(),
            "attempts": _sum_period(state, report_days, "attempts"),
            "raw_queries": _sum_period(state, report_days, "raw_queries"),
            "daily": daily,
        },
    }


def export(
    *,
    query_log: Path,
    state_path: Path,
    output_path: Path,
    client: str,
    client_name: str,
    quiet_window_minutes: int,
    now: datetime | None = None,
) -> dict[str, Any]:
    current = now or datetime.now().astimezone()
    state = update_state(
        query_log,
        _load_state(state_path),
        client=client,
        quiet_window=timedelta(minutes=quiet_window_minutes),
        now=current,
    )
    snapshot = build_snapshot(
        state,
        now=current,
        client=client,
        client_name=client_name,
        quiet_window_minutes=quiet_window_minutes,
    )
    _atomic_json_write(state_path, state, 0o600)
    _atomic_json_write(output_path, snapshot, 0o640)
    return snapshot


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="blocked-site-attempts",
        description="Export lightweight YouTube and X/Twitter attempt counts.",
    )
    parser.add_argument("--query-log", type=Path, default=DEFAULT_QUERY_LOG)
    parser.add_argument("--state-file", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--client", default=DEFAULT_CLIENT)
    parser.add_argument("--client-name", default=DEFAULT_CLIENT_NAME)
    parser.add_argument("--window-minutes", type=int, default=10)
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="also print the generated snapshot as JSON",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.window_minutes < 1:
        raise SystemExit("--window-minutes must be at least 1")
    try:
        snapshot = export(
            query_log=args.query_log,
            state_path=args.state_file,
            output_path=args.output,
            client=args.client,
            client_name=args.client_name,
            quiet_window_minutes=args.window_minutes,
        )
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
    if args.stdout:
        print(json.dumps(snapshot, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
