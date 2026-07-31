# Raspberry Pi architecture

## Proposed shape

Busby should behave like an appliance rather than a general-purpose website.
One Raspberry Pi owns data collection, caching, the local API, and the display.

```text
NJ Transit feeds
       |
       v
Pi data adapter --> local cache --> local HTTP API --> kiosk display
       |                 |                                |
       +---------- health and freshness -----------------+
```

AdGuard Home remains a separate root-owned service. A small timer incrementally
exports only aggregate YouTube and X/Twitter attempt counts:

```text
AdGuard query log --> focus exporter --> blocked-sites.json --> local API
        (root only)                       (sanitized)          --> kiosk panel
```

The Busby web process never receives AdGuard credentials or permission to read
the full DNS query log.

## Components

### Data adapter

- Fetches the public NJ Transit static GTFS schedule now.
- Will overlay realtime arrival and alert data after API access is approved.
- Filters to stop 11323, New York direction, and routes 160/163/164.
- Normalizes source records without changing their meaning.
- Applies timeouts, bounded retries, and conservative polling.
- Records the time of the last successful source update.

### Local cache

- Holds the latest normalized arrivals and alerts.
- Preserves scheduled fallback data through network outages.
- Uses atomic writes so power loss cannot leave a partial cache.
- Does not store API credentials.

### Local API

- Serves arrivals, alerts, freshness, and device health on localhost.
- Never exposes NJ Transit credentials.
- Returns explicit realtime, scheduled, stale, and unavailable states.

### Kiosk display

- Runs full-screen in a browser launched by the Pi.
- Orders trips by expected arrival.
- Uses large type and does not rely on color alone.
- Shows a visible last-updated time and degraded-data state.
- Avoids maps, search, accounts, and unrelated routes in the first release.
- Includes a compact Focus panel with today and seven-day blocked-site counts.

For the Waveshare 13.3-inch K panel, a headless Chromium renderer captures the
same local page at its native 960×680 resolution. The renderer converts the
capture to one-bit monochrome, performs a full SPI refresh no more frequently
than every five minutes, and returns the panel to deep sleep after every
refresh. A recurring timer schedules the next update five minutes after the
previous update completes.

### Device services

- A systemd service starts and supervises the Busby backend.
- A kiosk service opens the display after the backend is healthy.
- Both services restart after failures and start automatically after boot.

## Configuration

The stop, routes, direction, timezone, polling interval, and display behavior
belong in device configuration. Secrets belong in environment variables or a
root-readable environment file outside the repository.

## Feed and display rules

- Do not label data realtime when the last successful update is over one minute
  old.
- Preserve and display source destination text, including route variants.
- Do not silently invent arrival estimates.
- When realtime data is unavailable, label scheduled values explicitly.
- When all sources are unavailable, show the last update time and a clear
  service-unavailable state.

## Initial technology direction

The first executable slice is a dependency-free Python command-line
application. It downloads the official static GTFS ZIP, resolves MyBus stop
number 11323 to GTFS stop ID 1301, and builds a compact local schedule index.
This keeps repeated queries fast on a Raspberry Pi. A later local service and
display can consume the CLI's JSON output while sharing the same data adapter.
