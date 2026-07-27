from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from busby.focus import load_focus_snapshot
from busby.focus_export import export


CLIENT = "100.121.145.55"


def _query(
    timestamp: datetime,
    service: str,
    *,
    client: str = CLIENT,
    filtered: bool = True,
) -> dict:
    return {
        "T": timestamp.isoformat(),
        "QH": f"www.{service}.com",
        "QT": "A",
        "IP": client,
        "Result": {
            "ServiceName": service,
            "IsFiltered": filtered,
        },
    }


class FocusExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.log = self.root / "querylog.json"
        self.state = self.root / "state.json"
        self.output = self.root / "blocked-sites.json"
        self.now = datetime(2026, 7, 27, 9, 0, tzinfo=timezone(timedelta(hours=-4)))

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _append(self, *records: dict) -> None:
        with self.log.open("a", encoding="utf-8") as output:
            for record in records:
                output.write(json.dumps(record))
                output.write("\n")

    def _export(self) -> dict:
        return export(
            query_log=self.log,
            state_path=self.state,
            output_path=self.output,
            client=CLIENT,
            client_name="test-phone",
            quiet_window_minutes=10,
            now=self.now,
        )

    def test_groups_retries_and_ignores_other_clients(self) -> None:
        start = self.now - timedelta(hours=1)
        self._append(
            _query(start, "youtube"),
            _query(start + timedelta(minutes=1), "youtube"),
            _query(start + timedelta(minutes=12), "youtube"),
            _query(start + timedelta(minutes=13), "twitter"),
            _query(start + timedelta(minutes=14), "twitter", client="192.0.2.1"),
            _query(start + timedelta(minutes=15), "youtube", filtered=False),
        )

        payload = self._export()

        self.assertEqual(
            payload["today"]["attempts"],
            {"youtube": 2, "twitter": 1, "total": 3},
        )
        self.assertEqual(
            payload["today"]["raw_queries"],
            {"youtube": 3, "twitter": 1, "total": 4},
        )

    def test_incremental_state_only_reads_new_log_rows(self) -> None:
        start = self.now - timedelta(hours=1)
        self._append(_query(start, "youtube"))
        first = self._export()
        self.assertEqual(first["today"]["attempts"]["youtube"], 1)

        self._append(
            _query(start + timedelta(minutes=2), "youtube"),
            _query(start + timedelta(minutes=20), "youtube"),
        )
        second = self._export()

        self.assertEqual(second["today"]["attempts"]["youtube"], 2)
        self.assertEqual(second["today"]["raw_queries"]["youtube"], 3)

    def test_snapshot_loader_marks_old_data_stale(self) -> None:
        self.log.touch()
        self._export()

        payload = load_focus_snapshot(
            self.output,
            now=self.now + timedelta(hours=3),
        )

        self.assertTrue(payload["available"])
        self.assertTrue(payload["stale"])


if __name__ == "__main__":
    unittest.main()
