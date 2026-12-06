"""Load and validate the dashboard config file."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VALID_UNITS = ("metric", "imperial")
DEFAULT_REFRESH_MINUTES = 10

REQUIRED_KEYS = ("client_name", "units", "items")
OPTIONAL_KEYS = ("refresh_interval_minutes",)
ITEM_REQUIRED_KEYS = ("city",)
ITEM_OPTIONAL_KEYS = ("label", "alert_temp_above", "alert_temp_below")


class ConfigError(Exception):
    """Raised when the config file is missing, malformed or invalid."""


def _is_number(value: Any) -> bool:
    # bool is a subclass of int in Python, so exclude it explicitly
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _quote(keys: list[str]) -> str:
    return ", ".join(f"'{k}'" for k in keys)


def _check_keys(obj: dict, required: tuple, optional: tuple, where: str) -> None:
    missing = [k for k in required if k not in obj]
    if missing:
        word = "key" if len(missing) == 1 else "keys"
        raise ConfigError(f"{where}: missing required {word} {_quote(missing)}.")
    unknown = sorted(k for k in obj if k not in required + optional)
    if unknown:
        raise ConfigError(
            f"{where}: unknown key {_quote(unknown)}. "
            f"Allowed keys: {_quote(list(required + optional))}."
        )


def _validate_item(item: Any, index: int, source: str) -> dict[str, Any]:
    where = f"{source}, items[{index}]"
    if not isinstance(item, dict):
        raise ConfigError(f"{where}: each item must be an object like {{\"city\": \"Hanoi\"}}.")
    _check_keys(item, ITEM_REQUIRED_KEYS, ITEM_OPTIONAL_KEYS, where)

    city = item["city"]
    if not isinstance(city, str) or not city.strip():
        raise ConfigError(f"{where}: 'city' must be a non-empty string.")

    label = item.get("label", city)
    if not isinstance(label, str) or not label.strip():
        raise ConfigError(f"{where}: 'label' must be a non-empty string.")

    above = item.get("alert_temp_above")
    below = item.get("alert_temp_below")
    for name, value in (("alert_temp_above", above), ("alert_temp_below", below)):
        if value is not None and not _is_number(value):
            raise ConfigError(f"{where}: '{name}' must be a number, got {value!r}.")
    if above is not None and below is not None and below >= above:
        raise ConfigError(
            f"{where}: 'alert_temp_below' ({below}) must be lower than "
            f"'alert_temp_above' ({above})."
        )

    return {
        "city": city.strip(),
        "label": label.strip(),
        "alert_temp_above": above,
        "alert_temp_below": below,
    }


def load_config(path: str | Path) -> dict[str, Any]:
    """Read the config file, validate it and fill in defaults.

    Raises ConfigError with a message that names the file and the exact problem.
    """
    path = Path(path)
    source = path.name

    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(f"Config file not found: {path}") from None
    except OSError as e:
        raise ConfigError(f"Could not read config file {path}: {e.strerror}.") from None

    try:
        raw = json.loads(text)
    except json.JSONDecodeError as e:
        raise ConfigError(
            f"{source}: invalid JSON at line {e.lineno}, column {e.colno} ({e.msg})."
        ) from None

    if not isinstance(raw, dict):
        raise ConfigError(f"{source}: the top level must be a JSON object {{ ... }}.")
    _check_keys(raw, REQUIRED_KEYS, OPTIONAL_KEYS, source)

    client_name = raw["client_name"]
    if not isinstance(client_name, str) or not client_name.strip():
        raise ConfigError(f"{source}: 'client_name' must be a non-empty string.")

    units = raw["units"]
    if units not in VALID_UNITS:
        raise ConfigError(
            f"{source}: 'units' must be one of {_quote(list(VALID_UNITS))}, got {units!r}."
        )

    refresh = raw.get("refresh_interval_minutes", DEFAULT_REFRESH_MINUTES)
    if not _is_number(refresh) or refresh <= 0:
        raise ConfigError(
            f"{source}: 'refresh_interval_minutes' must be a positive number, got {refresh!r}."
        )

    items = raw["items"]
    if not isinstance(items, list) or not items:
        raise ConfigError(f"{source}: 'items' must be a non-empty list.")

    return {
        "client_name": client_name.strip(),
        "units": units,
        "refresh_interval_minutes": refresh,
        "items": [_validate_item(item, i, source) for i, item in enumerate(items)],
    }
    