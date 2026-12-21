# dsnsim

A visualizer for the Deep Space Network: Earth, the three DSN complexes, and the links to scheduled tracks, driven by the public DSN schedule and spacecraft trajectories.

Status: backend pipeline and viewer in place. Published hourly to GitHub Pages: https://mrkjhnstn.github.io/dsnsim/ (once Pages is enabled, see below). See [docs/plan.md](docs/plan.md) and [docs/feasibility.md](docs/feasibility.md).

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python3 -m dsnsim.serve          # builds the data, serves http://localhost:8002, rebuilds hourly
```

Options: `--port`, `--interval MINUTES`, `--no-build`, `--host 0.0.0.0` (let other machines connect).

## Backend

Requires Python 3.10+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Build the data files (fetches the schedule, Horizons vectors and TLEs)
python -m dsnsim.build --out site/data --check
```

Run it hourly (cron, launchd, etc.). The schedule is refreshed on every run; trajectories are reused for 24 hours.

| Output | Contents |
|---|---|
| `schedule.json` | Antennas, and one entry per activity: `kind` (`track` or `busy`), times, association, uplink windows |
| `ephem.json` | Geocentric J2000 positions (km) for each spacecraft and context body, on a uniform time grid |
| `meta.json` | Counts, trajectory source status, tracks whose spacecraft is below the horizon at mid-track |

Useful options:

- `--check` prints which trajectory source each mission resolved to, and any errors.
- `--schedule-file FILE --now ISO` builds from a saved schedule at a fixed time.
- `--skip-ephem` refreshes the schedule only.

Trajectory sources are set per mission in [`dsnsim/config.py`](dsnsim/config.py). A mission whose source fails is reported and keeps its previous trajectory while that still covers the current time; otherwise it falls back to a stand-in or is left out. A failure never stops the build.

## Viewer

Static files in `site/`; no build step. `python3 -m dsnsim.serve` serves it and keeps the data fresh; any static web server pointed at `site/` also works after a backend run.

- **Timeline:** scrub, play/pause (space), reverse, speed steps, NOW (N). Faster than real time, playback loops: on reaching either end it returns to the current time and continues at the same speed.
- **Views:** ALL, GOLDSTONE, CANBERRA, MADRID (keys 1–4). A complex view flies to the complex, holds 3 s, then pulls back over 10 s to the ALL distance; it follows the Earth's rotation and dims other links.
- **Antenna list:** each complex header shows its local day and time (e.g. "Sat Dec 5 14:28 PST", 24 h) at the displayed time.
- **Details:** hover or click a spacecraft or antenna (or a status-board row) for a card with range, light time, current and next activity. Esc closes it.
- **Timeline context:** with a card pinned, the scrub bar shows that antenna's, spacecraft's or planet's passes (cyan tracking, blue setup, gray teardown, amber busy). PREV PASS / NEXT PASS (keys `[` and `]`) jump between them.
- **Auto-tour:** TOUR (T) cycles ALL and each complex for unattended display, showing a card for each spacecraft in contact (ALL view, expanding the Moon, Mercury, Mars or Jupiter group as needed) and for each antenna (complex views); any click on the scene stops it. `?tour` in the URL starts it automatically.
- **Antenna list:** the ▸ triangle on DEEP SPACE NETWORK (key L) shows or hides it. Hidden by default on phones; the choice is remembered per device.
- **Phones:** with the antenna list hidden, the Earth moves left (landscape) or up (portrait) to clear the info card. In portrait the view buttons get their own row and the info card opens as a sheet above the controls; in landscape the top bar stays on one line and the antenna list scrolls.
- **Full screen:** F (not available in iPhone Safari, where the button is hidden).
- **Text size:** the Aa button (keys + and −) cycles 100% → 125% → 150% → 200% → 250%, scaling the panels, bars, scene labels and markers; the choice is remembered per device. `?scale=1.5` in the URL sets it for a kiosk screen. Hidden on phones.
- **Keep awake:** in full screen, or always when opened with `?kiosk`, the page asks the device to keep the screen on (Screen Wake Lock API). The status line says "screen kept awake" while it holds. On an iPad, Auto-Lock: Never in Settings is the most reliable backstop.
- **URL options:** `?t=2026-11-14T12:00:00Z` starts at a fixed time; `&view=MDSCC` starts on a complex; `&rate=600` sets the speed. `?kiosk` keeps the screen awake. `?scale=1.5` enlarges text.

The viewer reloads the data files every 5 minutes, so it picks up hourly backend runs without a refresh.

Display conventions: directions from Earth's centre are true; distance is logarithmic. The antennas of a complex are fanned out in a row so each is visible. Links leave the antenna vertically and bend toward the spacecraft. Spacecraft at the Moon, Mercury, Mars and Jupiter, and the ESCAPADE and MMS formations, are drawn as one marker whose label lists who is in contact; click it to fan them out in a ring and list them in a card. During setup a blue dashed line extends from the antenna, reaching the spacecraft at BOT; during teardown a gray dotted line retracts to the antenna.

## GitHub Pages

`.github/workflows/pages.yml` builds the data every hour and publishes `site/` to GitHub Pages. One-time setup: repository **Settings → Pages → Source: GitHub Actions**. It can also be run by hand from the Actions tab.

- Trajectories are cached between runs, so Horizons is queried about once a day.
- If the schedule can't be fetched the run fails and the last published version stays up.
- GitHub treats schedules as best-effort: in practice runs start every few hours, not hourly, and schedules pause after 60 days without repository activity. The viewer shows the data's age and warns once it is over 12 hours old.

## Sky view

`site/sky.html` is a separate page that uses the same data files: an azimuth/elevation sky chart for a DSN complex, or any site in the world (CUSTOM: latitude/longitude, or the browser's location).

- North up, east on the left (as seen looking up), zenith at the centre, horizon at the edge; a dotted ring at the 6° elevation limit; dashed lines for the celestial equator and the ecliptic. Engraved-style vignettes (Voyager, Juno at Jupiter, a Mars rover, Artemis II at the Moon) sit faintly in the corners when there is room beside the circle; they are generated by `tools/vignettes.py`. A starfield in the same style fills the rest of the background. The sky is shaded by the Sun's elevation (night, twilight, day), and the Moon is drawn with its phase.
- **TRACKS** sets how far ahead each spacecraft's path is drawn: NOW (dots only), 3H, 12H, 1D, 3D, 7D. Paths fade with time ahead; each dot has a one-hour tail behind it.
- At a complex, path segments and dots inside a scheduled pass use the main viewer's colours (setup, tracking, uplink, teardown), and labels name the antenna; those spacecraft get a ring around the dot and a boxed label outlined in the pass colour.
- The side list shows everything above the horizon with azimuth, elevation and antenna; click a row or a dot for details (range, light time, next rise or set, next pass).
- Same time controls, text size (Aa, `?scale=`), full screen and `?kiosk` keep-awake as the main viewer.
- **URL options:** `?site=GDSCC|CDSCC|MDSCC` or `?lat=..&lon=..`; `&span=now|3h|12h|1d|3d|7d`; `&t=...` and `&rate=...` as in the main viewer. The address updates as you change site and span, so it can be bookmarked.

Positions are computed in the browser from the site, using the same trajectories; precession and refraction are ignored (under a degree).

## Tests

```bash
pytest
```
