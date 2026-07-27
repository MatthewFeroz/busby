from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


DEFAULT_FOCUS_FILE = Path("/var/lib/busby/blocked-sites.json")
FOCUS_SCHEMA_VERSION = 1


def unavailable_focus(reason: str) -> dict[str, Any]:
    return {
        "available": False,
        "reason": reason,
        "generated_at": None,
        "today": {
            "attempts": {"youtube": 0, "twitter": 0, "total": 0},
        },
        "last_7_days": {
            "attempts": {"youtube": 0, "twitter": 0, "total": 0},
            "daily": [],
        },
    }


def load_focus_snapshot(
    path: str | Path = DEFAULT_FOCUS_FILE,
    *,
    now: datetime | None = None,
    stale_after: timedelta = timedelta(hours=2),
) -> dict[str, Any]:
    target = Path(path)
    try:
        with target.open(encoding="utf-8") as source:
            payload = json.load(source)
    except FileNotFoundError:
        return unavailable_focus("No focus report has been generated yet.")
    except (OSError, json.JSONDecodeError):
        return unavailable_focus("The focus report could not be read.")

    if payload.get("schema_version") != FOCUS_SCHEMA_VERSION:
        return unavailable_focus("The focus report format is not supported.")

    try:
        generated_at = datetime.fromisoformat(payload["generated_at"])
    except (KeyError, TypeError, ValueError):
        return unavailable_focus("The focus report has no valid timestamp.")
    if generated_at.tzinfo is None:
        generated_at = generated_at.replace(tzinfo=timezone.utc)

    current = now or datetime.now(timezone.utc)
    age = current.astimezone(timezone.utc) - generated_at.astimezone(timezone.utc)
    payload["available"] = True
    payload["stale"] = age > stale_after
    payload["age_seconds"] = max(0, int(age.total_seconds()))
    return payload
