from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from busby.cli import run
from busby.gtfs import build_index, departures, write_index


def _csv_text(fieldnames: list[str], rows: list[dict[str, str]]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def _fixture_zip(path: Path) -> None:
    files = {
        "stops.txt": _csv_text(
            ["stop_id", "stop_code", "stop_name", "stop_lat", "stop_lon"],
            [
                {
                    "stop_id": "1301",
                    "stop_code": "11323",
                    "stop_name": "PATERSON AVE AT MOZART ST",
                    "stop_lat": "40.838948",
                    "stop_lon": "-74.100503",
                },
                {
                    "stop_id": "11323",
                    "stop_code": "15766",
                    "stop_name": "AN UNRELATED STOP",
                    "stop_lat": "39.0",
                    "stop_lon": "-75.0",
                },
            ],
        ),
        "routes.txt": _csv_text(
            ["route_id", "route_short_name"],
            [
                {"route_id": "52", "route_short_name": "160"},
                {"route_id": "55", "route_short_name": "163"},
                {"route_id": "57", "route_short_name": "164"},
                {"route_id": "99", "route_short_name": "703"},
            ],
        ),
        "trips.txt": _csv_text(
            [
                "route_id",
                "service_id",
                "trip_id",
                "trip_headsign",
                "direction_id",
            ],
            [
                {
                    "route_id": "52",
                    "service_id": "SAT",
                    "trip_id": "t160",
                    "trip_headsign": "160 NEW YORK",
                    "direction_id": "0",
                },
                {
                    "route_id": "55",
                    "service_id": "SAT",
                    "trip_id": "t163",
                    "trip_headsign": "163 NEW YORK VIA UNION CITY",
                    "direction_id": "0",
                },
                {
                    "route_id": "57",
                    "service_id": "SAT",
                    "trip_id": "t164",
                    "trip_headsign": "164 NEW YORK",
                    "direction_id": "0",
                },
                {
                    "route_id": "52",
                    "service_id": "SAT",
                    "trip_id": "tnight",
                    "trip_headsign": "160 NEW YORK VIA UNION CITY",
                    "direction_id": "0",
                },
                {
                    "route_id": "52",
                    "service_id": "SAT",
                    "trip_id": "outbound",
                    "trip_headsign": "160 ELMWOOD PARK",
                    "direction_id": "1",
                },
                {
                    "route_id": "99",
                    "service_id": "SAT",
                    "trip_id": "other-route",
                    "trip_headsign": "703 AMERICAN DREAM",
                    "direction_id": "0",
                },
            ],
        ),
        "stop_times.txt": _csv_text(
            [
                "trip_id",
                "arrival_time",
                "departure_time",
                "stop_id",
                "stop_sequence",
            ],
            [
                {
                    "trip_id": "t160",
                    "arrival_time": "08:10:00",
                    "departure_time": "08:10:00",
                    "stop_id": "1301",
                    "stop_sequence": "10",
                },
                {
                    "trip_id": "t163",
                    "arrival_time": "08:15:00",
                    "departure_time": "08:15:00",
                    "stop_id": "1301",
                    "stop_sequence": "11",
                },
                {
                    "trip_id": "t164",
                    "arrival_time": "08:20:00",
                    "departure_time": "08:20:00",
                    "stop_id": "1301",
                    "stop_sequence": "12",
                },
                {
                    "trip_id": "tnight",
                    "arrival_time": "25:10:00",
                    "departure_time": "25:10:00",
                    "stop_id": "1301",
                    "stop_sequence": "13",
                },
                {
                    "trip_id": "outbound",
                    "arrival_time": "08:05:00",
                    "departure_time": "08:05:00",
                    "stop_id": "1301",
                    "stop_sequence": "20",
                },
                {
                    "trip_id": "other-route",
                    "arrival_time": "08:07:00",
                    "departure_time": "08:07:00",
                    "stop_id": "1301",
                    "stop_sequence": "30",
                },
                {
                    "trip_id": "t160",
                    "arrival_time": "08:00:00",
                    "departure_time": "08:00:00",
                    "stop_id": "9999",
                    "stop_sequence": "9",
                },
            ],
        ),
        "calendar_dates.txt": _csv_text(
            ["service_id", "date", "exception_type"],
            [
                {
                    "service_id": "SAT",
                    "date": "20260725",
                    "exception_type": "1",
                }
            ],
        ),
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)


class GtfsIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.zip_path = self.root / "feed.zip"
        _fixture_zip(self.zip_path)
        self.index = build_index(
            self.zip_path,
            source_url="https://example.test/feed.zip",
            downloaded_at=datetime.now(timezone.utc),
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_build_index_resolves_stop_code_and_filters_trips(self) -> None:
        self.assertEqual(self.index["stop"]["gtfs_stop_id"], "1301")
        self.assertEqual(self.index["stop"]["stop_code"], "11323")
        self.assertEqual(len(self.index["schedule"]), 4)
        self.assertEqual(
            {row["route"] for row in self.index["schedule"]},
            {"160", "163", "164"},
        )
        self.assertNotIn(
            "outbound", {row["trip_id"] for row in self.index["schedule"]}
        )

    def test_departures_returns_ordered_new_york_trips(self) -> None:
        at = datetime(2026, 7, 25, 8, 0, tzinfo=ZoneInfo("America/New_York"))
        rows = departures(self.index, at=at, window_minutes=30, limit=8)
        self.assertEqual([row["route"] for row in rows], ["160", "163", "164"])
        self.assertEqual([row["minutes_until"] for row in rows], [10, 15, 20])
        self.assertTrue(all(row["source"] == "scheduled" for row in rows))

    def test_departures_supports_gtfs_times_after_midnight(self) -> None:
        at = datetime(2026, 7, 26, 1, 0, tzinfo=ZoneInfo("America/New_York"))
        rows = departures(self.index, at=at, window_minutes=20, limit=8)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["trip_id"], "tnight")
        self.assertEqual(rows[0]["service_date"], "2026-07-25")
        self.assertEqual(rows[0]["minutes_until"], 10)

    def test_cli_emits_machine_readable_departures(self) -> None:
        cache = self.root / "cache"
        write_index(self.index, cache)
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = run(
                [
                    "--cache-dir",
                    str(cache),
                    "departures",
                    "--at",
                    "2026-07-25T08:00:00",
                    "--window",
                    "30",
                    "--json",
                ]
            )
        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["data_kind"], "scheduled")
        self.assertEqual(payload["stop"]["gtfs_stop_id"], "1301")
        self.assertEqual(len(payload["departures"]), 3)


if __name__ == "__main__":
    unittest.main()

