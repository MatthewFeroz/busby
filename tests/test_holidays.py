from __future__ import annotations

import io
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from busby.gtfs import build_index, departures, holiday_notice, refresh
from busby.holidays import GUIDE_URL, HolidayServiceError, holiday_service
from tests.test_gtfs import _fixture_zip

HOLIDAY_URL = "https://www.njtransit.com/bus-holiday-schedules/christmas-day-12252026"
PAGES = {
    GUIDE_URL: (
        f'<li><a href="{HOLIDAY_URL}">Christmas Day 12/25/26</a></li>'
        '<li><a href="/fares">Fares</a></li>'
    ),
    HOLIDAY_URL: (
        "<table><tr><td>Line #</td><td>Area</td><td>Holiday Service Level</td></tr>"
        "<tr><td>160</td><td>New York</td><td>Sunday</td></tr>"
        "<tr><td>162</td><td>New York</td><td>No Service</td></tr></table>"
    ),
}


class HolidayTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.zip_path = self.root / "feed.zip"
        _fixture_zip(self.zip_path)

    def test_reads_service_levels_for_configured_routes(self) -> None:
        def respond(request, timeout):
            return io.BytesIO(PAGES[request.full_url].encode())

        with patch("busby.holidays.urllib.request.urlopen", side_effect=respond):
            service = holiday_service(["160", "163"])

        self.assertEqual(service, {"2026-12-25": {"160": "Sunday"}})

    def test_departures_follow_the_published_level(self) -> None:
        index = build_index(self.zip_path, downloaded_at=datetime.now(timezone.utc))
        friday = datetime(2026, 7, 24, 8, 0, tzinfo=ZoneInfo("America/New_York"))
        self.assertEqual(departures(index, at=friday, window_minutes=30), [])

        index["holiday_service"] = {"2026-07-24": {"160": "Saturday"}}
        rows = departures(index, at=friday, window_minutes=30)
        self.assertEqual([row["trip_id"] for row in rows], ["t160"])
        self.assertEqual(rows[0]["departure"], "2026-07-24T08:10:00-04:00")

        index["holiday_service"] = {"2026-07-25": {"160": "No Service"}}
        saturday = friday.replace(day=25)
        rows = departures(index, at=saturday, window_minutes=30)
        self.assertEqual([row["route"] for row in rows], ["163", "164"])

    def test_notice_only_covers_special_timetables(self) -> None:
        index = {
            "holiday_service": {
                "2026-12-24": {"160": "Web Special"},
                "2026-12-25": {"160": "Sunday"},
            }
        }
        self.assertIn("special", holiday_notice(index, date(2026, 12, 24)))
        self.assertIsNone(holiday_notice(index, date(2026, 12, 25)))
        self.assertIsNone(holiday_notice(index, date(2026, 12, 26)))

    def test_refresh_keeps_known_holidays_when_the_guide_is_unavailable(self) -> None:
        known = {"2026-12-25": {"160": "Sunday"}}
        source = self.zip_path.as_uri()
        with patch("busby.gtfs.holiday_service", return_value=known):
            refresh(self.root / "cache", source_url=source)
        with patch("busby.gtfs.holiday_service", side_effect=HolidayServiceError):
            index = refresh(self.root / "cache", source_url=source)

        self.assertEqual(index["holiday_service"], known)


if __name__ == "__main__":
    unittest.main()
