# Busby

Busby is a Raspberry Pi arrival board for the New York-bound NJ Transit buses
at Paterson Avenue and Mozart Street in East Rutherford, New Jersey.

## Deployment

| Setting | Value |
| --- | --- |
| Transit agency | NJ Transit |
| Stop | PATERSON AVE AT MOZART ST |
| NJ Transit stop number | 11323 |
| Direction | New York |
| Routes | 160, 163, 164 |
| Device | Raspberry Pi |
| Time zone | America/New_York |

## Product goals

- Show the next New York-bound 160, 163, and 164 buses at a glance.
- Make imminent buses visually obvious from across a room.
- Show delays, cancellations, detours, and stale-data warnings clearly.
- Start automatically when the Raspberry Pi boots.
- Keep displaying the last known schedule during temporary network failures.
- Remain readable and usable on a small always-on screen.

## Initial scope

The first usable release should include:

1. A full-screen arrival board for routes 160, 163, and 164 toward New York.
2. Realtime arrival estimates with scheduled-time fallback.
3. Route, destination, minutes-away, and data-freshness indicators.
4. Relevant NJ Transit service alerts.
5. Automatic startup and recovery on a Raspberry Pi.
6. A local status page for setup and troubleshooting.

Busby will consume NJ Transit data on the Pi, cache it locally, and serve the
display from the Pi. API credentials must never be exposed to the browser.

## Repository layout

```text
config/     Example device configuration
deploy/     Raspberry Pi service and kiosk units
hardware/   Waveshare panel and Raspberry Pi enclosure model
docs/       Product and architecture notes
src/busby/  GTFS indexer and command-line application
tests/      Automated tests
```

## Command-line application

Busby currently uses NJ Transit's public static GTFS feed. The output is
scheduled data, not live predictions. Realtime data will be overlaid after API
access is approved.

Install locally:

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

Download and index the latest schedule:

```bash
.venv/bin/busby refresh
```

Show upcoming departures:

```bash
.venv/bin/busby departures
```

Query a specific time or gather JSON:

```bash
.venv/bin/busby departures --at 2026-07-25T07:30:00 --window 90
.venv/bin/busby departures --json
```

Inspect the cached feed:

```bash
.venv/bin/busby status
```

Run the local arrival-board display:

```bash
.venv/bin/busby serve
```

Then open <http://127.0.0.1:8080>. The board shows scheduled departures and a
small Focus panel with blocked YouTube and X/Twitter activity. The focus panel
reads a sanitized snapshot; the web process never reads the root-only AdGuard
query log.

Generate or inspect the Focus snapshot:

```bash
sudo .venv/bin/blocked-site-attempts --stdout
.venv/bin/busby focus
```

`blocked-site-attempts` incrementally reads only new AdGuard log entries after
its first run. It groups blocked DNS retries within ten minutes as one
approximate attempt and writes `/var/lib/busby/blocked-sites.json`.

The GTFS ZIP and compact stop-specific index are stored in
`~/.cache/busby` by default. Set `BUSBY_CACHE_DIR` or pass `--cache-dir` to
change that location. Busby refreshes a cache older than 24 hours
automatically.

The GTFS feed lists normal weekday service on holidays, so each refresh also
reads NJ Transit's [holiday service guide](https://www.njtransit.com/holiday-service-guide)
and uses the Saturday, Sunday, or no-service level published for each route.
On days with a special timetable, the board warns that times may be wrong.

Run the tests:

```bash
PYTHONPATH=src python3 -m unittest discover -v
```

## Raspberry Pi services

Deployment files live in [`deploy/`](deploy/):

- `busby.service` supervises the local display server on port 8080.
- `busby-focus.timer` refreshes the sanitized Focus snapshot every five
  minutes without repeatedly scanning the full AdGuard log.
- `busby-kiosk.desktop` opens Chromium full-screen at the next desktop login.

The deployed service uses a locked-down `busby` system account and keeps
writable cache/state under `/var/lib/busby`.

## Waveshare 13.3-inch K e-paper

The e-paper renderer targets the 960×680 black-and-white Waveshare
13.3-inch K panel. It captures the local Busby board with Chromium, converts it
to a crisp one-bit PNG, performs a full display refresh, and puts the panel
back into deep sleep.

Create a preview without touching the hardware:

```bash
.venv/bin/busby-epaper --render-only
```

The deployment includes `busby-epaper.service` and a continuous timer. After
each completed panel update, the timer waits five minutes and starts the next
one. The timer is intentionally not enabled by installation: first seat the
HAT on the Pi's 40-pin header with the power disconnected, verify its
orientation, and run one manual refresh. Five minutes is above Waveshare's
documented minimum 180-second refresh interval.

## Getting started

- [Product brief](docs/product-brief.md)
- [Raspberry Pi architecture](docs/architecture.md)
- [Example device configuration](config/busby.example.toml)

NJ Transit requires registration for access to some developer feeds. Keep any
issued credentials in environment variables or a local untracked configuration
file.
