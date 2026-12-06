import json

import pytest

from forward_deployee.config import ConfigError, load_config

VALID = {
    "client_name": "TravelCo",
    "units": "metric",
    "refresh_interval_minutes": 5,
    "items": [
        {"city": "Hanoi", "label": "Hanoi office", "alert_temp_above": 35},
        {"city": "London"},
    ],
}


@pytest.fixture
def write_config(tmp_path):
    """Write a dict (or raw text) to a temp config.json and return its path."""
    def _write(data):
        path = tmp_path / "config.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path
    return _write


def without(d, key):
    return {k: v for k, v in d.items() if k != key}


# ---------- valid config ----------

def test_valid_config_loads(write_config):
    cfg = load_config(write_config(VALID))
    assert cfg["client_name"] == "TravelCo"
    assert cfg["units"] == "metric"
    assert cfg["refresh_interval_minutes"] == 5
    assert cfg["items"][0] == {
        "city": "Hanoi", "label": "Hanoi office",
        "alert_temp_above": 35, "alert_temp_below": None,
    }


def test_defaults_are_filled_in(write_config):
    cfg = load_config(write_config(without(VALID, "refresh_interval_minutes")))
    assert cfg["refresh_interval_minutes"] == 10
    assert cfg["items"][1]["label"] == "London"   # label defaults to city


def test_repo_config_files_are_valid():
    """The committed config files must always load."""
    assert len(load_config("config.json")["items"]) == 5
    assert len(load_config("config.broken.json")["items"]) == 5


# ---------- missing required keys (done criterion) ----------

@pytest.mark.parametrize("key", ["client_name", "units", "items"])
def test_missing_required_key_is_named(write_config, key):
    with pytest.raises(ConfigError, match=f"missing required key '{key}'"):
        load_config(write_config(without(VALID, key)))


def test_multiple_missing_keys_all_named(write_config):
    with pytest.raises(ConfigError, match="missing required keys 'units', 'items'"):
        load_config(write_config({"client_name": "TravelCo"}))


def test_item_missing_city_names_the_item(write_config):
    data = {**VALID, "items": [{"city": "Hanoi"}, {"label": "No city"}]}
    with pytest.raises(ConfigError, match=r"items\[1\]: missing required key 'city'"):
        load_config(write_config(data))


# ---------- file and JSON problems ----------

def test_missing_file_raises(tmp_path):
    with pytest.raises(ConfigError, match="Config file not found"):
        load_config(tmp_path / "nope.json")


def test_invalid_json_reports_line(write_config):
    with pytest.raises(ConfigError, match="invalid JSON at line 2"):
        load_config(write_config('{\n  "client_name": "TravelCo",,\n}'))


def test_top_level_must_be_object(write_config):
    with pytest.raises(ConfigError, match="top level must be a JSON object"):
        load_config(write_config([1, 2, 3]))


# ---------- bad values ----------

@pytest.mark.parametrize("field, value, message", [
    ("client_name", "", "'client_name' must be a non-empty string"),
    ("units", "kelvin", "'units' must be one of"),
    ("refresh_interval_minutes", 0, "must be a positive number"),
    ("refresh_interval_minutes", "10", "must be a positive number"),
    ("items", [], "'items' must be a non-empty list"),
])
def test_bad_top_level_values(write_config, field, value, message):
    with pytest.raises(ConfigError, match=message):
        load_config(write_config({**VALID, field: value}))


@pytest.mark.parametrize("item, message", [
    ("Hanoi", "each item must be an object"),
    ({"city": "  "}, "'city' must be a non-empty string"),
    ({"city": "Hanoi", "alert_temp_above": "hot"}, "'alert_temp_above' must be a number"),
    ({"city": "Hanoi", "alert_temp_above": 10, "alert_temp_below": 20}, "must be lower than"),
])
def test_bad_item_values(write_config, item, message):
    with pytest.raises(ConfigError, match=message):
        load_config(write_config({**VALID, "items": [item]}))


# ---------- typos in key names ----------

def test_unknown_top_level_key_raises(write_config):
    with pytest.raises(ConfigError, match="unknown key 'unit'"):
        load_config(write_config({**VALID, "unit": "metric"}))


def test_unknown_item_key_raises(write_config):
    data = {**VALID, "items": [{"city": "Hanoi", "alert_temp_abov": 35}]}
    with pytest.raises(ConfigError, match="unknown key 'alert_temp_abov'"):
        load_config(write_config(data))
        