# ClientBridge: weather dashboard for TravelCo

A config-driven internal dashboard built on top of a small OpenWeatherMap API client.
The client team edits one JSON file to choose which cities are tracked; no code changes needed.

Built during the SkillMe remote Forward Deployed Engineer internship
(Week 1: API wrapper · Week 2: config-driven dashboard).

## Client scenario: TravelCo

TravelCo is a small travel agency that sends staff to client sites in five cities.
Every morning, their operations team checks this dashboard to see current weather
in each city and decide whether any trip needs to be rescheduled or needs extra
preparation. The list of cities changes as TravelCo wins or loses clients, and the
operations team wants to add or remove cities, rename how they appear, and set
temperature alerts themselves, by editing a config file, without asking an
engineer to change code.

## Features

- **Config-driven:** add, remove or rename tracked cities in `config.json`; the dashboard follows.
- **Validated config:** a broken config shows one clear message naming the file and the exact problem
  (missing key, wrong value, typo in a key name, invalid JSON with line number).
- **Partial failures handled:** a misspelled city shows an error on its own card; every other city still loads.
- **Refresh + last updated:** a "Refresh data" button re-fetches from the live API; the last update time is always shown.
  Data is also re-fetched when it is older than the configured interval or when the config changes.
- **Temperature alerts:** optional per-city thresholds highlight cards that are too hot or too cold.
- **Day / Night / Auto theme.**
- **Resilient API client:** retries on timeouts and 5xx, 5-minute cache, one `ApiClientError` type,
  and the API key never appears in error messages.

## Setup

1. Get a free API key at https://openweathermap.org/api (new keys can take a while to activate).
2. Install dependencies with [uv](https://docs.astral.sh/uv/):
   ```bash
   uv sync
   ```
3. Create your `.env` from the example and add your key:
   ```bash
   cp .env.example .env
   ```
   `.env` is in `.gitignore` and must never be committed.

## Run the dashboard

```bash
uv run streamlit run app.py
```

Opens at http://localhost:8501. Stop it with `Ctrl + C`.

Use a different config file with the `CONFIG_PATH` environment variable, for example the
included config with one deliberately misspelled city:

```bash
CONFIG_PATH=config.broken.json uv run streamlit run app.py
```

## Config file format

`config.json` lives in the repo root. Example:

```json
{
  "client_name": "TravelCo",
  "units": "metric",
  "refresh_interval_minutes": 10,
  "items": [
    { "city": "Hanoi", "label": "Hanoi office", "alert_temp_above": 35 },
    { "city": "London", "label": "London client site", "alert_temp_below": 0 },
    { "city": "Singapore" }
  ]
}
```

| Field | Required | Default | Meaning |
|---|---|---|---|
| `client_name` | yes | | Shown as the dashboard title |
| `units` | yes | | `metric` (°C) or `imperial` (°F) |
| `refresh_interval_minutes` | no | `10` | Data older than this is re-fetched on the next page interaction |
| `items` | yes | | Non-empty list of tracked cities |
| `items[].city` | yes | | City name sent to OpenWeatherMap; must be spelled correctly |
| `items[].label` | no | same as `city` | Display name on the card; any text |
| `items[].alert_temp_above` | no | none | Highlight the card when the temperature is above this value |
| `items[].alert_temp_below` | no | none | Highlight the card when the temperature is below this value |

Rules:
- Unknown keys are rejected, so a typo such as `alert_temp_abov` is reported instead of silently ignored.
- `alert_temp_below` must be lower than `alert_temp_above` when both are set.
- Thresholds use the same units as `units`.
- After editing the file, reload the browser page to see the change.

The config contains no secrets and is safe to commit. The API key lives only in `.env`.

## Command-line client (Week 1)

```bash
uv run python -m forward_deployee.main "Ho Chi Minh City"
uv run python -m forward_deployee.main Xyzabcnotacity      # prints a one-line error, no traceback
```

## Tests

```bash
uv run pytest -v
```

Tests mock the HTTP layer, so they run without an API key or network access.

## Project structure

```
app.py                        Streamlit dashboard (UI only)
config.json                   TravelCo config
config.broken.json            Same config with one misspelled city, for testing
.streamlit/config.toml        Streamlit theme settings
src/forward_deployee/
  weather_client.py           ApiClient: requests, retries, cache, typed results
  config.py                   load_config(): validation and defaults
  dashboard.py                fetch_rows(), alerts and freshness logic (no Streamlit, fully tested)
  main.py                     Week 1 command-line client
tests/                        pytest suite for each module
```
