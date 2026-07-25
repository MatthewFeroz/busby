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
docs/       Product and architecture notes
```

Application and deployment directories will be added with the first executable
slice.

## Getting started

The repository currently contains the project foundation rather than an
application runtime.

- [Product brief](docs/product-brief.md)
- [Raspberry Pi architecture](docs/architecture.md)
- [Example device configuration](config/busby.example.toml)

NJ Transit requires registration for access to some developer feeds. Keep any
issued credentials in environment variables or a local untracked configuration
file.
