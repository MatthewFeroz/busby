# Busby product brief

## Problem

Bus riders need a quick, trustworthy way to answer three questions:

1. Where is my bus?
2. When will it reach my stop?
3. Has service changed?

Busby should answer those questions without requiring riders to understand a
transit agency's internal route or scheduling systems.

## Primary users

- Daily commuters checking a familiar route
- Occasional riders finding a nearby stop or route
- Riders responding to delays, detours, and missed connections

## First-release experience

A rider can open Busby, find a stop or route, see active buses on a map, review
upcoming arrivals, and understand any relevant service alerts.

## Candidate data sources

- GTFS Schedule for routes, stops, trips, and timetables
- GTFS Realtime vehicle positions
- GTFS Realtime trip updates
- GTFS Realtime service alerts

## Suggested delivery phases

### Phase 1: Data foundation

- Select the first transit agency.
- Import and validate its static GTFS feed.
- Poll or stream its GTFS Realtime feeds.
- Normalize vehicle, trip, route, stop, and alert data.

### Phase 2: Rider experience

- Build the live map.
- Add route and stop search.
- Add stop arrival boards.
- Add route views and service alerts.

### Phase 3: Reliability

- Detect stale or missing realtime data.
- Add observability and feed-health reporting.
- Measure arrival-estimate accuracy.
- Improve accessibility, performance, and mobile behavior.

## Decisions to make

- First city or transit agency
- Web-only or web plus native mobile
- Frontend framework and mapping provider
- Backend language and API style
- Database and geospatial requirements
- Hosting and deployment target
- Whether user accounts, favorites, or notifications are in the first release

## Success criteria

- A rider can reach relevant arrival information in a few interactions.
- Live data clearly communicates its freshness.
- The application remains useful when realtime feeds are delayed or unavailable.
- Core screens work with keyboard navigation and common assistive technology.

