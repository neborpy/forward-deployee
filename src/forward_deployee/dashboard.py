"""Dashboard logic that does not depend on Streamlit, so it can be unit tested."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from forward_deployee.weather_client import ApiClient, ApiClientError


def check_alert(temp: float, item: dict[str, Any]) -> dict[str, Any] | None:
    """Compare a temperature with the item's optional thresholds.

    Returns {"kind": "heat" | "cold", "threshold": value} when a threshold is crossed,
    otherwise None. Thresholds are strict: exactly at the threshold is not an alert.
    """
    above = item.get("alert_temp_above")
    below = item.get("alert_temp_below")
    if above is not None and temp > above:
        return {"kind": "heat", "threshold": above}
    if below is not None and temp < below:
        return {"kind": "cold", "threshold": below}
    return None


def fetch_rows(client: ApiClient, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fetch current weather for every configured item.

    One failing item never stops the others: each item gets its own row, either
    with the weather data ("ok": True) or with a readable error ("ok": False).
    Successful rows also carry "alert": None or {"kind", "threshold"}.
    Rows keep the same order as the config.
    """
    rows = []
    for item in items:
        row = {"label": item["label"], "city": item["city"]}
        try:
            row["data"] = client.get_current_weather(item["city"])
            row["ok"] = True
            row["alert"] = check_alert(row["data"]["temp"], item)
        except ApiClientError as e:
            row["ok"] = False
            row["error"] = str(e)
        except Exception as e:  # safety net: a bug must not take down the whole dashboard
            row["ok"] = False
            # Only the exception type, never str(e), so nothing sensitive can leak
            row["error"] = f"Unexpected error ({type(e).__name__})."
        rows.append(row)
    return rows


def is_stale(fetched_at: datetime | None, now: datetime, interval_minutes: float) -> bool:
    """True when there is no data yet, or the data is older than the refresh interval."""
    if fetched_at is None:
        return True
    return now - fetched_at >= timedelta(minutes=interval_minutes)


def format_age(fetched_at: datetime, now: datetime) -> str:
    """Human-friendly age of the data, e.g. 'just now', '3 min ago', '2 h ago'."""
    seconds = max(0, int((now - fetched_at).total_seconds()))
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{seconds // 60} min ago"
    return f"{seconds // 3600} h ago"
    