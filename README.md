# Flight Tracker

An Angular application for viewing airport schedules and tracking flights on a map.

## Requirements

- Node.js compatible with the versions supported by Angular 16
- npm
- RapidAPI keys for AeroDataBox and API Ninjas to load airport schedules, airport search, and airline logos

## Configure API access

Edit `src/environments/environment.ts` and set:

- `RAPID_API_KEY`: RapidAPI key subscribed to AeroDataBox and Airlines by API Ninjas
- `AIRLABS_API_KEY`: AirLabs API key for live aircraft tracking

Flight tracking uses the AirLabs Flight Information endpoint, which looks up flights by IATA flight number and returns position data when the flight is live.

The API keys are included in the browser bundle when building this frontend. Do not use unrestricted keys; restrict them through the provider and consider moving API calls behind a server-side proxy for production. If `AIRLABS_API_KEY` is left blank, airport schedules continue to work, while live map tracking is disabled.

## Run locally

```sh
npm ci
npm start
```

Open `http://localhost:4200/` or https://flight-tracking.fastapicloud.dev/app/. Without the two RapidAPI keys, the app shell starts but cannot load airport data. Live aircraft tracking additionally requires `AIRLABS_API_KEY`; without it, tracking controls are disabled while schedules remain available.

## Build

```sh
npm run build
```

The production build is written to `dist/grocery-store-app/`.

## Tests

```sh
npm test
```

The repository currently has no checked-in unit test specs.
