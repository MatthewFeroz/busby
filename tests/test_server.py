from __future__ import annotations

import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from busby.gtfs import BusbyError, build_index, load_index, write_index
from busby.server import BoardData
from tests.test_gtfs import _fixture_zip


class BoardDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.cache = self.root / "cache"
        self.zip_path = self.root / "feed.zip"
        _fixture_zip(self.zip_path)
        self._write_cache(age=timedelta(hours=25))
        self.board = BoardData(
            cache_dir=self.cache,
            focus_file=self.root / "missing-focus.json",
        )

    def _write_cache(self, *, age: timedelta) -> None:
        index = build_index(
            self.zip_path,
            downloaded_at=datetime.now(timezone.utc) - age,
        )
        write_index(index, self.cache)

    def test_old_cache_is_served_while_one_refresh_runs(self) -> None:
        release = threading.Event()

        def slow_refresh(destination: Path, *, source_url: str) -> dict:
            release.wait(5)
            self._write_cache(age=timedelta(0))
            return load_index(destination)

        with patch("busby.server.refresh", side_effect=slow_refresh) as refresh:
            first, first_status = self.board.payload()
            second, second_status = self.board.payload()
            self.assertTrue(self.board._refresh_thread.is_alive())
            release.set()
            self.board._refresh_thread.join(5)
            third, _ = self.board.payload()

        self.assertEqual((first_status, second_status), (200, 200))
        self.assertGreater(first["cache_age_seconds"], 24 * 3600)
        self.assertGreater(second["cache_age_seconds"], 24 * 3600)
        self.assertLess(third["cache_age_seconds"], 60)
        self.assertEqual(refresh.call_count, 1)

    def test_failed_refresh_warns_until_one_succeeds(self) -> None:
        with patch("busby.server.refresh", side_effect=BusbyError("offline")):
            self.board.payload()
            self.board._refresh_thread.join(5)
            payload, status = self.board.payload()
            self.board._refresh_thread.join(5)

        self.assertEqual(status, 200)
        self.assertEqual(payload["warning"], "Schedule refresh failed: offline")

        self._write_cache(age=timedelta(0))
        payload, _ = self.board.payload()
        self.assertIsNone(payload["warning"])


if __name__ == "__main__":
    unittest.main()
