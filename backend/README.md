# Flight Tracker backend

A FastAPI app that sits between the Angular frontend and the flight data providers. It keeps the API keys on the server, checks requests before they cost quota, and also serves the built frontend, so the whole app runs from one address.

- **Live:** https://flight-tracking.fastapicloud.dev
- **Providers:** AeroDataBox and Airlines by API Ninjas through RapidAPI, and [AirLabs](https://airlabs.co) for live positions
- **Demo mode:** serves recorded data instead, with no keys and no quota. Visitors switch between LIVE (the default) and DEMO with the toggle on the main page

## Folder layout

```
backend/
├── main.py              # creates the app: HTTP client, CORS, frontend at /, API at /api
├── config.py            # settings from environment variables or .env
├── models.py            # pydantic models for provider data and API responses
├── utility.py           # input checks (date format, ICAO code, time range)
├── routers/routes.py    # the /api endpoints
├── services/
│   ├── network.py       # live mode: calls the providers
│   └── demo.py          # demo mode: answers from demo_data/
├── demo_data/           # recorded airports, schedules and airline logos
├── scripts/record_demo_data.py   # records new demo data from the real APIs
└── dist/                # the built Angular app (generated, see below)
```

`network.py` and `demo.py` provide the same functions. `routers/routes.py` loads both and picks one for each request from the `X-Data-Mode` header (`live` or `demo`), which the frontend sends from the visitor's LIVE/DEMO toggle (saved in their browser). Without the header, requests are live.

## Requirements

- Python 3.13
- [uv](https://docs.astral.sh/uv/)

## Settings

Copy `.env.example` to `.env` and fill it in. `.env` is git-ignored and is never uploaded by `fastapi deploy`.

| Setting | Purpose |
|---|---|
| `FLIGHTS_API_URL`, `AIRPORT_API_URL`, `AIRPORT_SUGGESTIONS_API_URL` | AeroDataBox endpoints (schedules, airport details, airport search) |
| `AIRLINES_API_URL` | Airlines by API Ninjas endpoint (airline logos) |
| `AIRLABS_API_URL` | AirLabs flight endpoint (live positions) |
| `RAPID_API_KEY` | One RapidAPI key, subscribed to AeroDataBox and Airlines by API Ninjas |
| `AIRLABS_API_KEY` | AirLabs key |
| `DEMO_MODE` | `false` (default): live by default, and visitors can switch to demo on the main page. `true`: demo only, with no API keys needed |

In live mode the app refuses to start if any API setting is missing, and lists the missing names. In demo mode only `DEMO_MODE=true` is needed.

Settings are read once at startup: environment variables first, then `.env`. Restart the server after changing them.

## Running locally

From this folder:

```
uv run fastapi dev
```

- API: http://127.0.0.1:8000/api/status
- API documentation: http://127.0.0.1:8000/docs
- Frontend (if `dist/` has been built): http://127.0.0.1:8000/

For frontend work with live reload, also run `npm start` in the project root and use http://localhost:4200. CORS allows that address.

## Endpoints

All under `/api`. Every endpoint has a demo-mode equivalent.

| Endpoint | Returns | Provider |
|---|---|---|
| `GET /status` | `{"demo": true\|false}` | none |
| `GET /airports/{icao}/schedule?start=…&end=…` | Arrivals and departures between two local times (`YYYY-MM-DDTHH:MM`, end after start) | AeroDataBox |
| `GET /airports/suggestions?name=…` | Up to 8 airports matching 3–60 characters of text | AeroDataBox |
| `GET /airports/{icao}` | One airport's details | AeroDataBox |
| `GET /airlines/{name}/logo` | `{"logo_url": "…"}`, or `""` when there is no logo | Airlines by API Ninjas |
| `GET /flights/{flight number}` | The flight's live position, altitude, heading and route | AirLabs |

Error responses:
- **422:** invalid input (for example a malformed ICAO code)
- **404:** unknown airport
- **429:** the provider's rate limit was reached
- **502:** provider error or unexpected data
- **504:** provider timeout

Airline logos are cached in memory, including "no logo" answers, so each airline is looked up once per server run.

## The frontend

The Angular app is built into `dist/` and served at `/` with `index.html` as the fallback, so pages such as `/tracking` work on reload. API routes always take priority. From the project root:

```
ng build --output-path backend/dist
```

## Deploying (FastAPI Cloud)

1. Build the frontend into `dist/` (above).
2. Set the settings as FastAPI Cloud environment variables (dashboard, or `uv run fastapi cloud env set NAME`). `.env` is not uploaded.
3. From this folder:

   ```
   uv run fastapi deploy
   ```

   The first run asks you to sign in and links the folder to an app, saved in `.fastapicloud/` (git-ignored).

After changing a setting, deploy again so the app restarts with it. Logs: `uv run fastapi cloud logs`.

## Demo data

`demo_data/` holds one recorded day for Dublin (EIDW), London Heathrow (EGLL), Dubai (OMDB) and New York JFK (KJFK). In demo mode:
- the recorded day is shifted to the requested dates,
- statuses are worked out from the current time,
- live positions are simulated along each flight's route.

To record new data (uses real API quota: 3 AeroDataBox calls per airport, plus one logo lookup per new airline):

```
uv run python scripts/record_demo_data.py --airports EIDW,EGLL,OMDB,KJFK
```

Re-running replaces the airports named and keeps the others.
