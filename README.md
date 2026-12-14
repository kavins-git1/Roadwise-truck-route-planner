# Roadwise

Roadwise compares truck routes using hourly weather forecasts at the times the driver is expected to reach their checkpoints. The React interface shows all returned route options, the recommended route, a checkpoint table, and a 48-hour animated forecast layer.

## Run the app

Use Python 3.12 and Node.js 22. Install the backend dependencies and start Django.

```sh
python -m venv .venv
# PowerShell: .\.venv\Scripts\Activate.ps1
# Bash: source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py runserver
```

In a second terminal, start the frontend.

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). The initial Denver–Albuquerque example uses three illustrative routes and simulated weather. For a live request, enter a city, city and state, or latitude and longitude for each endpoint, then choose **Analyze trip**. Departure times use the time zone shown by the browser, including when that time zone differs from the origin's.

## How the scoring works

1. Django requests a truck route plus two alternatives from Valhalla. If fewer than three distinct paths return, up to three follow-up searches avoid small areas along the existing routes. The planner filters near-duplicates and limits added detours to 40% more distance and 60% more time than the primary route. The app reports when fewer than three options qualify. Cargo weight affects weather risk. Routing uses a generic truck profile without custom gross weight, axle weight, or dimensions.
2. Roadwise includes both endpoints and samples every 10, 25, or 50 route miles. Between maneuver boundaries it distributes the provider's estimated maneuver duration by distance. Live ETAs apply these driving durations to the submitted departure time. They do not include rest stops, future traffic, or delay from weather.
3. Open-Meteo wind speed at 10 m is linearly interpolated at each ETA. Rain includes showers. Rain and snowfall use the one-hour accumulation for the hour ending at or just after the ETA. Rain is converted from millimeters and snowfall depth from centimeters. Wind uses sustained speed.
4. The highest condition after load adjustments controls the checkpoint. Shared rain and snow endpoints take the higher band. The explicitly stated greater-than cutoffs for No Travel remain strict. Load cutoffs are also strict.

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | <25 | 25 to <35 | 35 to <45 | 45 to <55 | ≥55 |
| Rain (in/hr) | <0.10 | 0.10 to <0.25 | 0.25 to <0.50 | 0.50 to 1.00 | >1.00 |
| Snow (in/hr) | <0.5 | 0.5 to <1.0 | 1.0 to <2.0 | 2.0 to 3.0 | >3.0 |

Winds from 45 to under 55 mph become No Travel above 30,000 lb. Winds from 35 to under 45 mph become Severe above 40,000 lb.

5. Each checkpoint represents the road from the midpoint to the previous sample to the midpoint to the next. Average risk weights scores 0–4 by assigned distance. Routes with any No Travel or Unknown miles are ineligible for recommendation. Eligible routes sort by Severe miles, High miles, average risk, then drive time. A confirmed No Travel reading stays No Travel even if another weather measurement is missing.
6. The slider applies one forecast time to the entire corridor, from the current forecast hour through +48 hours. Colors on the checkpoint dots and the recommendation continue to use each checkpoint's own ETA. Weather data is fetched in batches and reused when the slider moves.

Trips can depart up to seven days ahead and cover up to 3,000 miles per route. Forecast availability depends on the provider and location. Use this as a planning aid and check current road closures and vehicle-specific restrictions before driving.

## Checks

```sh
python manage.py check
python manage.py test
npm --prefix frontend ci
npm --prefix frontend run build
```

The backend tests cover severity boundaries, strict load rules, missing forecasts, distance weighting, the recommendation order, maneuver-based checkpoint ETAs, provider parsing, and the example trip API.

## Deploy

The project ships as a single same-origin Django service. The Docker build compiles React, collects static assets, and serves both through Gunicorn and WhiteNoise. No database is needed. On Render, create a Blueprint from this repository using `render.yaml`. The Blueprint provisions the service and generates the Django secret. The health endpoint is `/api/health/`.

| Environment setting | Purpose |
| --- | --- |
| `DJANGO_DEBUG` | Set to `0` on a public deployment. |
| `DJANGO_SECRET_KEY` | Required when debug mode is off. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames. The Render hostname is included automatically. |
| `VALHALLA_URL`, `VALHALLA_API_KEY` | Configure a Valhalla-compatible `/route` endpoint and optional key. |
| `GEOCODER_URL` | Open-Meteo-compatible city search endpoint. |
| `WEATHER_URL`, `WEATHER_API_KEY` | Open-Meteo-compatible forecast endpoint and optional customer key. |
| `VITE_MAP_STYLE` | Optional MapLibre style URL, read when building the frontend. Defaults to OpenFreeMap Positron. |

The default endpoints are suitable for a low-volume assessment. Check each provider's published terms before deploying for sustained or commercial traffic. The vector basemap uses OpenFreeMap and falls back to bundled geographic boundaries when street tiles or WebGL are unavailable. The attribution stays on the map and in the page footer.

[Valhalla API](https://valhalla.github.io/valhalla/api/route/api-reference/) · [Open-Meteo forecast](https://open-meteo.com/en/docs) · [Open-Meteo geocoding](https://open-meteo.com/en/docs/geocoding-api) · [OpenFreeMap](https://openfreemap.org/) · [Render Blueprints](https://render.com/docs/blueprint-spec)

The [walkthrough script](docs/walkthrough.md) follows the same workflow a reviewer sees in the application.
