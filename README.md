# Busby

Busby is a bus-tracking application focused on making live vehicle locations,
arrival estimates, routes, stops, and service information easy to understand.

## Product goals

- Show buses moving on a map in near real time.
- Provide useful arrival estimates for each stop.
- Let riders find routes, stops, and nearby service quickly.
- Surface delays, detours, and service alerts clearly.
- Remain fast and accessible on mobile devices.

## Initial scope

The first usable release should include:

1. A map with live bus locations.
2. Route and stop search.
3. Stop-level upcoming arrivals.
4. Route details and service alerts.
5. A data-ingestion service for a transit agency's static and realtime feeds.

GTFS and GTFS Realtime are the expected starting data formats, but the
application stack and first transit agency have not yet been selected.

## Repository layout

```text
docs/       Product and architecture notes
```

Application directories will be added once the frontend, backend, database,
deployment target, and first transit data source are chosen.

## Getting started

The repository currently contains the project foundation rather than an
application runtime. See [docs/product-brief.md](docs/product-brief.md) for the
first-release plan and open decisions.

