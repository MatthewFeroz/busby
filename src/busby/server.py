from __future__ import annotations

import json
import mimetypes
import threading
from datetime import datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from busby.focus import DEFAULT_FOCUS_FILE, load_focus_snapshot
from busby.holidays import holiday_notice
from busby.gtfs import (
    DEFAULT_SOURCE_URL,
    BusbyError,
    cache_age,
    departures,
    load_index,
    refresh,
)

MAX_CACHE_AGE = timedelta(hours=24)


class BoardData:
    def __init__(
        self,
        *,
        cache_dir: Path,
        focus_file: Path,
        source_url: str = DEFAULT_SOURCE_URL,
    ) -> None:
        self.cache_dir = cache_dir
        self.focus_file = focus_file
        self.source_url = source_url
        self._lock = threading.Lock()
        self._refresh_thread: threading.Thread | None = None
        self._refresh_error: str | None = None

    def _refresh_in_background(self) -> None:
        if self._refresh_thread and self._refresh_thread.is_alive():
            return
        self._refresh_thread = threading.Thread(target=self._refresh, daemon=True)
        self._refresh_thread.start()

    def _refresh(self) -> None:
        try:
            refresh(self.cache_dir, source_url=self.source_url)
        except Exception as exc:
            self._refresh_error = f"Schedule refresh failed: {exc}"
        else:
            self._refresh_error = None

    def payload(self) -> tuple[dict[str, Any], int]:
        zone = ZoneInfo("America/New_York")
        now = datetime.now(zone)
        warning: str | None = None
        refreshed = False

        with self._lock:
            try:
                index = load_index(self.cache_dir)
            except BusbyError:
                try:
                    index = refresh(self.cache_dir, source_url=self.source_url)
                    refreshed = True
                except BusbyError as exc:
                    return (
                        {
                            "as_of": now.isoformat(),
                            "error": str(exc),
                            "focus": load_focus_snapshot(self.focus_file),
                        },
                        HTTPStatus.SERVICE_UNAVAILABLE,
                    )
            if cache_age(index) > MAX_CACHE_AGE:
                warning = self._refresh_error
                self._refresh_in_background()

        rows = departures(index, at=now, window_minutes=180, limit=8)
        age = cache_age(index)
        return (
            {
                "as_of": now.isoformat(),
                "data_kind": "scheduled",
                "cache_refreshed": refreshed,
                "cache_age_seconds": max(0, int(age.total_seconds())),
                "warning": warning or holiday_notice(index, now.date()),
                "stop": index["stop"],
                "filters": index["filters"],
                "departures": rows,
                "focus": load_focus_snapshot(self.focus_file),
            },
            HTTPStatus.OK,
        )


def _static_asset(name: str) -> bytes:
    return files("busby").joinpath("static", name).read_bytes()


def handler_for(board: BoardData) -> type[BaseHTTPRequestHandler]:
    class BusbyHandler(BaseHTTPRequestHandler):
        server_version = "Busby/0.2"

        def do_GET(self) -> None:
            path = self.path.partition("?")[0]
            if path == "/api/board":
                payload, status = board.payload()
                self._send_json(payload, status)
                return
            if path == "/health":
                payload, status = board.payload()
                self._send_json(
                    {
                        "ok": status == HTTPStatus.OK,
                        "as_of": payload["as_of"],
                        "focus_available": payload["focus"].get("available", False),
                    },
                    status,
                )
                return

            assets = {
                "/": "index.html",
                "/index.html": "index.html",
                "/app.js": "app.js",
                "/styles.css": "styles.css",
            }
            asset = assets.get(path)
            if asset is None:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            try:
                content = _static_asset(asset)
            except OSError:
                self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            mime_type = mimetypes.guess_type(asset)[0] or "application/octet-stream"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{mime_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def _send_json(self, payload: dict[str, Any], status: int) -> None:
            content = json.dumps(payload, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args: object) -> None:
            # systemd captures a concise access line without reverse DNS work.
            print(f"{self.client_address[0]} - {format % args}")

    return BusbyHandler


def serve(
    *,
    cache_dir: Path,
    focus_file: Path = DEFAULT_FOCUS_FILE,
    source_url: str = DEFAULT_SOURCE_URL,
    bind: str = "127.0.0.1",
    port: int = 8080,
) -> None:
    board = BoardData(
        cache_dir=cache_dir,
        focus_file=focus_file,
        source_url=source_url,
    )
    server = ThreadingHTTPServer((bind, port), handler_for(board))
    print(f"Busby display available at http://{bind}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
