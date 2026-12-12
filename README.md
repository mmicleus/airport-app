# Flight Tracker

A web app for looking up any airport's arrivals and departures and following flights on a live map. It has an Angular frontend and a FastAPI backend. The backend calls the flight data providers and also serves the frontend, so the whole app runs from one address.

**Live:** https://flight-tracking.fastapicloud.dev

## Features

- **Airport search:** find an airport by name or city. Recently viewed airports are remembered in the browser.
- **Arrivals and departures board** for the selected airport:
  - times, status, gate, terminal and check-in area;
  - airline logos;
  - pages of results;
  - a refresh every 3 minutes.
- **Flight details:** click a flight to open a panel with its full information.
- **Flight alerts:** watch a flight with the bell button to be told when it is delayed, cancelled, diverted, departs, is approaching or lands.
- **Live map tracking:** add flights to the map (Google Maps) and follow their positions, which refresh every minute. If there is no live position, the app shows an estimated one along the route.
- **LIVE / DEMO toggle:** LIVE (the default) uses real flight data. DEMO uses recorded data for Dublin, London Heathrow, Dubai and New York JFK, so it needs no API keys and uses no quota. Each visitor's choice is saved in their browser.

## How it works

```
Browser (Angular)  ──/api──▶  FastAPI backend  ──▶  AeroDataBox via RapidAPI      (schedules, airports)
                                    │          ──▶  API Ninjas via RapidAPI       (airline logos)
                                    │          ──▶  AirLabs                       (live positions)
                                    └── serves the built Angular app at /
```

- **Frontend** (`src/`): Angular 16 and Angular Material. It talks only to the backend, at `/api`, and never directly to the flight data providers. The map uses the Google Maps JavaScript API.
- **Backend** (`backend/`): FastAPI with httpx. It:
  - keeps the provider API keys on the server;
  - checks every request before it uses quota;
  - serves the built frontend.
- **Data mode:** the frontend saves the visitor's LIVE/DEMO choice in the browser and sends it with every API request as the `X-Data-Mode` header (`live` or `demo`).
  - The backend loads both data sources: `services/network.py` (real providers) and `services/demo.py` (recorded data). It picks one for each request.
  - Requests without the header are treated as live.
  - Switching modes reloads the page, so nothing from the previous mode is left in memory.

## Project layout

```
airport-app/
├── src/                           # Angular frontend
│   ├── app/
│   │   ├── landing-page/          # airport search, arrivals/departures board, flight details, alerts, LIVE/DEMO toggle
│   │   ├── map/                   # map page: tracked flights on Google Maps and their table
│   │   ├── about/                 # about page
│   │   ├── navbar/
│   │   ├── shared/                # alert, pagination and spinner components
│   │   └── services/              # API calls, data mode (saved choice + header), utilities
│   ├── environments/              # API address and Google Maps key (development and production)
│   └── main.ts                    # loads the Google Maps script, then starts Angular
├── backend/                       # FastAPI backend
│   ├── main.py                    # creates the app: HTTP client, CORS, frontend at /, API at /api
│   ├── config.py                  # settings from environment variables or .env
│   ├── models.py                  # pydantic models for provider data and API responses
│   ├── utility.py                 # input checks (date format, ICAO code, time range)
│   ├── routers/routes.py          # the /api endpoints and the live/demo choice
│   ├── services/
│   │   ├── network.py             # live mode: calls the providers
│   │   └── demo.py                # demo mode: answers from demo_data/
│   ├── demo_data/                 # recorded airports, schedules and airline logos
│   ├── scripts/record_demo_data.py  # records new demo data from the real APIs
│   └── dist/                      # the built Angular app (generated, see "Building and deploying")
├── angular.json
└── package.json
```

## Requirements

- Node.js 16 or 18 and npm (supported by Angular 16)
- Python 3.13 and [uv](https://docs.astral.sh/uv/)
- A **Google Maps JavaScript API** key, for the map page
- API keys, for live mode only:
  - a **RapidAPI** key subscribed to AeroDataBox and Airlines by API Ninjas;
  - an **AirLabs** key for live positions.

Without provider keys, the app still runs in DEMO mode.

## Settings

### Backend

In `backend/`, copy `.env.example` to `.env` and fill it in. `.env` is git-ignored and is never uploaded by `fastapi deploy`.

| Setting | Purpose |
|---|---|
| `FLIGHTS_API_URL`, `AIRPORT_API_URL`, `AIRPORT_SUGGESTIONS_API_URL` | AeroDataBox endpoints (schedules, airport details, airport search) |
| `AIRLINES_API_URL` | Airlines by API Ninjas endpoint (airline logos) |
| `AIRLABS_API_URL` | AirLabs flight endpoint (live positions) |
| `RAPID_API_KEY` | One RapidAPI key, subscribed to AeroDataBox and Airlines by API Ninjas |
| `AIRLABS_API_KEY` | AirLabs key |
| `DEMO_MODE` | `false` (default): live by default, and visitors can switch to demo. `true`: demo only, and no API keys are needed |

- **Live mode:** the backend refuses to start if any API setting is missing, and lists the missing names.
- **Demo-only mode:** only `DEMO_MODE=true` is needed.
- **When settings are read:** once, at startup. Environment variables take precedence over `.env`. Restart the server after changing them.

### Frontend

The frontend has no provider keys. `src/environments/` holds two settings:

| File | `apiUrl` | Used by |
|---|---|---|
| `environment.ts` | `http://127.0.0.1:8000/api` | `npm start` (development) |
| `environment.prod.ts` | `/api` (same address as the page) | `ng build` (production) |

Both files also hold `googleMapsApiKey`. `main.ts` uses it to load the Maps script before Angular starts.

This key is always visible in the browser, as with every Google Maps web app. In the Google Cloud console, restrict it to your site's addresses (HTTP referrers) and to the Maps JavaScript API.

## Running locally

Run the backend and the frontend in two terminals.

**1. Backend**, from `backend/`:

```sh
uv sync
uv run fastapi dev
```

- API: http://127.0.0.1:8000/api/status
- Interactive API documentation: http://127.0.0.1:8000/docs
- Built frontend, if `backend/dist/` exists: http://127.0.0.1:8000/

**2. Frontend**, from the project root, with live reload:

```sh
npm ci
npm start
```

Open http://localhost:4200.
- The backend allows this address through CORS.
- Use `localhost`, not `127.0.0.1`, for the frontend address, or the browser will block the API calls.

## API

All endpoints are under `/api`, and each works in both live and demo mode.

| Endpoint | Returns | Provider |
|---|---|---|
| `GET /status` | `{"demo", "liveAvailable", "demoAvailable"}`: the mode this request was served in, and which modes the server offers | none |
| `GET /airports/{icao}/schedule?start=…&end=…` | Arrivals and departures between two local times (`YYYY-MM-DDTHH:MM`; end after start, at most 12 hours apart) | AeroDataBox |
| `GET /airports/suggestions?name=…` | Up to 8 airports matching 3–60 characters of text | AeroDataBox |
| `GET /airports/{icao}` | One airport's details | AeroDataBox |
| `GET /airlines/{name}/logo` | `{"logo_url": "…"}`, or `""` when there is no logo | Airlines by API Ninjas |
| `GET /flights/{flight number}` | The flight's live position, altitude, heading and route | AirLabs |

Send `X-Data-Mode: demo` to get demo data.

Error responses:
- **422:** invalid input, such as a malformed ICAO code or a time range over 12 hours
- **404:** unknown airport, or no schedule
- **429:** the provider's rate limit was reached
- **502:** provider error or unexpected data
- **504:** provider timeout

In live mode, airline logos are cached in memory, including "no logo" answers, so each airline is looked up once per server run.

## Building and deploying

The backend serves the frontend from `backend/dist/` at `/`.
- Unknown page addresses fall back to `index.html`, so Angular pages work when reloaded.
- API routes always take priority.
- HTML is sent with `Cache-Control: no-cache`, so visitors get a new deployment straight away.

**1. Build the frontend** from the project root:

```sh
npx ng build --output-path backend/dist
```

In Git Bash on Windows, prefix the command with `MSYS_NO_PATHCONV=1`.

`backend/dist/` is a snapshot of the frontend at build time. Rebuild it whenever the frontend changes, or the deployed site will show the old version.

**2. Set the backend settings** as FastAPI Cloud environment variables, in the dashboard or with `uv run fastapi cloud env set NAME`. `.env` is not uploaded.

**3. Deploy** from `backend/`:

```sh
uv run fastapi deploy
```

- The first run asks you to sign in and links the folder to an app. The link is saved in `backend/.fastapicloud/`, which is git-ignored.
- After changing a setting, deploy again so the app restarts with it.
- Logs: `uv run fastapi cloud logs`.

## Demo data

`backend/demo_data/` holds one recorded day for each of these airports:
- Dublin (EIDW)
- London Heathrow (EGLL)
- Dubai (OMDB)
- New York JFK (KJFK)

In demo mode:
- the recorded day is shifted to the requested dates;
- flight statuses are worked out from the current time;
- live positions are simulated along each flight's route.

To record new data, run this from `backend/`:

```sh
uv run python scripts/record_demo_data.py --airports EIDW,EGLL,OMDB,KJFK
```

This uses real API quota: 3 AeroDataBox calls per airport, plus one logo lookup for each airline not already recorded. Re-running replaces the airports named and keeps the others. The backend loads demo data at startup, so restart it after recording.

## Notes

- **Size warnings:** the production build reports two size warnings. The first-load bundle is about 690 kB uncompressed, against a 500 kB limit. The landing page's styles are about 3 kB, against a 2 kB limit. Neither stops the build.
- **Tests:** the repository has no unit tests yet. `npm test` runs Karma.
