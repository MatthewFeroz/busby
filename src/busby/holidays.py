from __future__ import annotations

import re
import urllib.request
from datetime import date
from html.parser import HTMLParser
from http.client import HTTPException
from typing import Any, Iterable
from urllib.parse import urljoin

GUIDE_URL = "https://www.njtransit.com/holiday-service-guide"
LINK_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\s*$")


class HolidayServiceError(RuntimeError):
    pass


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self.rows: list[list[str]] = []
        self._href: str | None = None
        self._text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self.rows.append([])
        if tag in ("a", "td"):
            self._text = ""
        if tag == "a":
            self._href = dict(attrs).get("href")

    def handle_data(self, data: str) -> None:
        self._text += data

    def handle_endtag(self, tag: str) -> None:
        text = " ".join(self._text.split())
        if tag == "td" and self.rows:
            self.rows[-1].append(text)
        if tag == "a" and self._href:
            self.links.append((self._href, text))
            self._href = None


def _fetch(url: str) -> _Page:
    request = urllib.request.Request(url, headers={"User-Agent": "transit-display/1.0"})
    page = _Page()
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            page.feed(response.read().decode("utf-8", errors="replace"))
    except (OSError, HTTPException, ValueError) as exc:
        raise HolidayServiceError(f"Unable to read {url}: {exc}") from exc
    return page


def holiday_service(routes: Iterable[str]) -> dict[str, dict[str, str]]:
    wanted = frozenset(routes)
    service: dict[str, dict[str, str]] = {}
    for href, text in _fetch(GUIDE_URL).links:
        url = urljoin(GUIDE_URL, href)
        match = LINK_DATE.search(text)
        if not match or not url.startswith("https://www.njtransit.com/"):
            continue
        month, day, year = (int(part) for part in match.groups())
        try:
            holiday = date(year if year > 99 else 2000 + year, month, day)
        except ValueError:
            continue
        levels = {
            row[0]: row[2]
            for row in _fetch(url).rows
            if len(row) > 2 and row[0] in wanted
        }
        if levels:
            service[holiday.isoformat()] = levels
    return service


def holiday_notice(index: dict[str, Any], day: date) -> str | None:
    levels = index.get("holiday_service", {}).get(day.isoformat(), {})
    if set(levels.values()) <= {"Weekday", "Saturday", "Sunday", "No Service"}:
        return None
    return (
        "NJ Transit has a special holiday schedule today. "
        "These times may be wrong; check njtransit.com."
    )
