# Forward Deployee: OpenWeatherMap client

A small Python wrapper around the OpenWeatherMap API, with clean return data, a single
`ApiClientError` for every failure, retries for transient errors, and a 5-minute in-memory cache.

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

## Run the CLI

```bash
uv run python -m forward_deployee.main "Ho Chi Minh City"
```

Try a failure case. It prints a one-line error instead of a traceback:

```bash
uv run python -m forward_deployee.main Xyzabcnotacity
```

## Use the client

```python
from forward_deployee.weather_client import ApiClient, ApiClientError

client = ApiClient(api_key)
client.get_current_weather("Hanoi")   # -> dict
client.get_forecast("Hanoi", days=2)  # -> list[dict], 3-hour steps, 1-5 days
```

Code: `src/forward_deployee/weather_client.py`

## Test

```bash
uv run pytest
```

Tests mock the HTTP layer, so they run without an API key or network access.

---
Owner: Marilyn · Last verified: 2026-12-06
