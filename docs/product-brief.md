# Busby product brief

## Purpose

Busby is a dedicated Raspberry Pi display for one bus stop:

- **Stop:** PATERSON AVE AT MOZART ST
- **NJ Transit stop number:** 11323
- **Direction:** New York
- **Routes:** 160, 163, and 164

It should answer two questions immediately: which New York-bound bus is next,
and how long until it arrives?

## Primary users

- People near the stop deciding when to leave
- Regular commuters choosing among routes 160, 163, and 164
- A device administrator maintaining the Raspberry Pi

## First-release experience

A glanceable, full-screen board lists the next New York-bound buses in arrival
order. Each row shows route, destination variant, estimated minutes, and whether
the value is realtime or scheduled. Urgent service alerts appear without hiding
the arrivals.

## Data sources

- NJ Transit static GTFS for schedules and fallback arrivals
- NJ Transit realtime bus data for arrival estimates
- NJ Transit service alerts for routes 160, 163, and 164

Some NJ Transit feeds require developer registration and credentials. The
device will fetch and cache data server-side so credentials never reach the
display browser.

## Suggested delivery phases

### Phase 1: Working arrival board

- Create a local Pi service and full-screen web display.
- Support stop 11323 and routes 160, 163, and 164 from configuration.
- Integrate realtime estimates after credentials are configured.
- Fall back to scheduled arrivals when realtime data is unavailable.

### Phase 2: Appliance behavior

- Start the service and kiosk automatically on boot.
- Recover from feed, network, browser, and process failures.
- Add a local health page and structured logs.
- Make setup reproducible on a clean Raspberry Pi OS installation.

### Phase 3: Display refinement

- Tune typography and colors for the selected screen and viewing distance.
- Add optional audio or visual leave-now alerts.
- Add dark/light behavior appropriate for the installation location.

## Decisions to make

- Raspberry Pi model and Raspberry Pi OS version
- Screen size, resolution, orientation, and connection type
- Whether the display is touch-enabled
- Whether arrival alerts should use sound
- NJ Transit developer-feed credentials
- Refresh interval within NJ Transit's usage limits

## Success criteria

- The next useful bus can be understood in under two seconds.
- Only New York-bound 160, 163, and 164 trips are shown.
- Live data clearly communicates its freshness.
- Scheduled arrivals remain available during realtime-feed outages.
- The application recovers automatically after power and network interruptions.
- The display runs for seven days without manual intervention.
