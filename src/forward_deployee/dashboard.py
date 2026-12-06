"""Dashboard logic that does not depend on Streamlit, so it can be unit tested."""

from __future__ import annotations

from typing import Any

from forward_deployee.weather_client import ApiClient, ApiClientError


def fetch_rows(client: ApiClient, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fetch current weather for every configured item.

    One failing item never stops the others: each item gets its own row, either
    with the weather data ("ok": True) or with a readable error ("ok": False).
    Rows keep the same order as the config.
    """
    rows = []
    for item in items:
        row = {"label": item["label"], "city": item["city"]}
        try:
            row["data"] = client.get_current_weather(item["city"])
            row["ok"] = True
        except ApiClientError as e:
            row["ok"] = False
            row["error"] = str(e)
        except Exception as e:  # safety net: a bug must not take down the whole dashboard
            row["ok"] = False
            # Only the exception type, never str(e), so nothing sensitive can leak
            row["error"] = f"Unexpected error ({type(e).__name__})."
        rows.append(row)
    return rows
    