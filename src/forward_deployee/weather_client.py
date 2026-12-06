"""OpenWeatherMap API client with error handling, retries and caching."""

from __future__ import annotations

import time
from typing import Any

import requests


class ApiClientError(Exception):
    """The only exception ApiClient raises to its callers."""


class ApiClient:
    BASE_URL = "https://api.openweathermap.org/data/2.5"
    RETRIES = 2          # extra attempts after the first one
    RETRY_DELAY = 1.0    # seconds between attempts
    TIMEOUT = 10         # seconds per request
    CACHE_TTL = 300      # 5 minutes
    UNIT_SYMBOLS = {"metric": "°C", "imperial": "°F"}

    def __init__(
        self,
        api_key: str | None,
        units: str = "metric",
        cache_ttl: float = CACHE_TTL,
    ) -> None:
        if not api_key:
            raise ApiClientError(
                "Missing API key. Set OPENWEATHER_API_KEY in your .env file."
            )
        if units not in self.UNIT_SYMBOLS:
            raise ApiClientError(
                f"Invalid units '{units}'. Use one of: {', '.join(self.UNIT_SYMBOLS)}."
            )
        self._api_key = api_key
        self.units = units
        self.cache_ttl = cache_ttl
        self.session = requests.Session()
        self._cache: dict[tuple, tuple[float, Any]] = {}

    @property
    def unit_symbol(self) -> str:
        """Temperature symbol for the configured units, e.g. '°C'."""
        return self.UNIT_SYMBOLS[self.units]

    def clear_cache(self) -> None:
        """Drop all cached responses so the next call hits the live API."""
        self._cache.clear()

    # ---------- internals ----------

    def _get(self, path: str, params: dict[str, Any]) -> Any:
        """Return cached data if still fresh, otherwise call the API."""
        # The API key is added later in _request, so it never becomes part of the cache key.
        cache_key = (path, tuple(sorted(params.items())))
        cached = self._cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < self.cache_ttl:
            return cached[1]

        data = self._request(path, params)
        self._cache[cache_key] = (time.monotonic(), data)
        return data

    def _request(self, path: str, params: dict[str, Any]) -> Any:
        url = f"{self.BASE_URL}/{path}"
        full_params = {**params, "appid": self._api_key, "units": self.units}
        attempts = self.RETRIES + 1

        for attempt in range(1, attempts + 1):
            try:
                resp = self.session.get(url, params=full_params, timeout=self.TIMEOUT)
            except (requests.Timeout, requests.ConnectionError) as e:
                if attempt < attempts:
                    time.sleep(self.RETRY_DELAY)
                    continue
                # Do not include str(e): it contains the request URL, and the URL contains the API key.
                raise ApiClientError(
                    f"Network error: could not reach OpenWeatherMap after "
                    f"{attempts} attempts ({type(e).__name__})."
                ) from None
            except requests.RequestException:
                raise ApiClientError("Request failed before reaching the API.") from None

            if resp.status_code >= 500:
                if attempt < attempts:
                    time.sleep(self.RETRY_DELAY)
                    continue
                raise ApiClientError(
                    f"OpenWeatherMap server error (HTTP {resp.status_code}) "
                    f"after {attempts} attempts."
                )
            if resp.status_code == 401:
                raise ApiClientError("Invalid API key, or the key is not activated yet.")
            if resp.status_code == 404:
                raise ApiClientError(f"City not found: '{params.get('q')}'.")
            if resp.status_code == 429:
                raise ApiClientError("Rate limit exceeded. Wait a moment and try again.")
            if resp.status_code != 200:
                raise ApiClientError(f"Unexpected response from API (HTTP {resp.status_code}).")

            try:
                return resp.json()
            except ValueError:
                raise ApiClientError("API returned a response that is not valid JSON.") from None

        raise ApiClientError("Request failed for an unknown reason.")  # safety net

    @staticmethod
    def _clean_city(city: str) -> str:
        if not isinstance(city, str) or not city.strip():
            raise ApiClientError("City name must be a non-empty string.")
        return city.strip()

    # ---------- public methods ----------

    def get_current_weather(self, city: str) -> dict[str, Any]:
        """Current weather for a city, in the client's units."""
        data = self._get("weather", {"q": self._clean_city(city)})
        try:
            return {
                "city": str(data["name"]),
                "country": str(data["sys"]["country"]),
                "temp": float(data["main"]["temp"]),
                "feels_like": float(data["main"]["feels_like"]),
                "humidity": int(data["main"]["humidity"]),
                "description": str(data["weather"][0]["description"]),
                "units": self.units,
            }
        except (KeyError, IndexError, TypeError, ValueError):
            raise ApiClientError("Unexpected response format from the weather API.") from None

    def get_forecast(self, city: str, days: int = 3) -> list[dict[str, Any]]:
        """Forecast in 3-hour steps for 1-5 days, in the client's units."""
        if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 5:
            raise ApiClientError("days must be an integer from 1 to 5.")
        data = self._get("forecast", {"q": self._clean_city(city), "cnt": days * 8})
        try:
            return [
                {
                    "time": str(item["dt_txt"]),
                    "temp": float(item["main"]["temp"]),
                    "description": str(item["weather"][0]["description"]),
                }
                for item in data["list"]
            ]
        except (KeyError, IndexError, TypeError, ValueError):
            raise ApiClientError("Unexpected response format from the forecast API.") from None
            