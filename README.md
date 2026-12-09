# RouterB

RouterB plans fuel purchases along a US driving route. Give it an origin, a destination, and the fuel already in the tank. It returns where to stop, how many gallons to buy, and the estimated amount paid at each stop.

A **Django JSON API** powers a **React and Leaflet** interface with an interactive map and a stop-by-stop fuel breakdown. API clients can use the returned GeoJSON or open a standalone SVG map.

## Run locally

Use Python 3.12 or newer and Node.js 20.19+ on the 20.x line or Node.js 22.12+. Routing and map tiles require internet access.

1. Clone the repository. Copy the assessment attachment `fuel-prices-for-be-assessment.csv` into `backend/data/`, or set `ROUTER_FUEL_CSV` to its absolute path. The original price file is distributed separately. The offline place index and supplemental station coordinates are included.
2. Start Django from the repository root in PowerShell.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-django.txt
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8010
```

3. Start the frontend from the repository root in a second terminal.

```powershell
cd frontend
npm ci
npm run dev
```

Open [the route planner](http://localhost:5173/). Vite proxies API requests to Django on port 8010. The Django planner runs without PostgreSQL or database migrations. On macOS or Linux, use `python3 -m venv .venv` and `.venv/bin/python` for the backend commands.

## Try the API

Import the [Postman collection](./RouterB.postman_collection.json) or send a request from PowerShell.

```powershell
$trip = @{
    start = 'Dallas, TX'
    finish = 'Denver, CO'
    initial_fuel_gallons = 50
} | ConvertTo-Json

$plan = Invoke-RestMethod 'http://127.0.0.1:8010/api/routes/' -Method Post -ContentType 'application/json' -Body $trip
$plan.fuel | ConvertTo-Json -Depth 5
```

`start` and `finish` accept US cities with two-letter state codes or full US street addresses. `initial_fuel_gallons` accepts a number from 0 to 50 and defaults to 50. Try **Dallas, TX → Oklahoma City, OK** with a full tank for a trip with no fuel stops.

| Endpoint | Result |
| --- | --- |
| `GET /health/` | Fuel catalog status and priced station count |
| `POST /api/routes/` | Distance, driving duration, fuel totals, itemized stops, and GeoJSON in `map` |
| `GET /api/routes/<id>/map.svg` | Standalone SVG at the returned `map_url`, cached in the API process for up to 30 minutes |

Each entry in `fuel.stops` includes the station address, mile marker, price per gallon, purchase quantity, and cost. `fuel.total_cost_usd` is the estimated cost of fuel purchased during the trip.

Common errors include `400` for invalid input, `422` when an endpoint, route, or feasible fuel plan cannot be found, `502` for an upstream provider failure, and `503` when the fuel catalog is unavailable.

## How it works

1. **Resolve the route.** City lookups use the bundled GeoNames index. Full addresses can use the US Census Geocoder. A city-to-city cache miss normally needs one OSRM request for road distance and geometry. Changing the starting fuel can reuse that cached route.
2. **Find stations.** The catalog groups price observations by OPIS station ID and uses the median retail price. A spatial grid selects nearby stations and projects them onto mile markers along the route. Trips that fit within their starting fuel range skip this search.
3. **Plan purchases.** A 50-gallon tank at 10 mpg gives the truck a maximum range of 500 miles. If a cheaper station is reachable, the planner buys enough fuel to get there. Otherwise, it targets a full tank or just enough to finish.
4. **Render the plan.** The JSON response provides the full route and numbered stops used in the interactive map and SVG.

Stations are matched within five miles of the route. The fuel calculation excludes station detours. Station coordinates can fall back to city centroids, and the response reports each stop’s coordinate accuracy. Prices reflect the supplied dataset.

## Project layout

| Path | Purpose |
| --- | --- |
| [backend/routeplanner/](./backend/routeplanner/) | Django API, routing and geocoding, station matching, fuel optimizer, SVG renderer, and tests |
| [backend/data/](./backend/data/) | Offline place index and supplemental station coordinates |
| [frontend/](./frontend/) | React trip form, Leaflet map, and fuel breakdown |

The project runs through Django. The repository also includes an earlier FastAPI scaffold under `backend/app/`.

## Verification

Run the backend suite from `backend`.

```powershell
.\.venv\Scripts\python.exe manage.py test routeplanner
```

Run the frontend checks from `frontend` after installing dependencies.

```sh
npm run lint
npm run build
```

## Data sources

- The US place index is derived from [GeoNames](https://www.geonames.org/) data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). To rebuild it, download the [US data dump](https://download.geonames.org/export/dump/US.zip) and run `python scripts/build_places.py US.zip data/us-places.csv.gz` from `backend`.
- Routing uses [OSRM](https://routing.openstreetmap.de/about.html) and data from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Set `ROUTER_OSRM_URL` to your own instance for sustained use.
- Street-address lookup uses the [US Census Geocoder](https://www.census.gov/data/developers/data-sets/Geocoding-services.html).
