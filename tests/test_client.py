from unittest.mock import Mock, patch

import pytest
import requests

from forward_deployee.weather_client import ApiClient, ApiClientError

FAKE_KEY = "SECRET_KEY_123"

WEATHER_JSON = {
    "name": "Hanoi",
    "sys": {"country": "VN"},
    "main": {"temp": 25, "feels_like": 27.5, "humidity": 80},
    "weather": [{"description": "light rain"}],
}
FORECAST_JSON = {
    "list": [
        {"dt_txt": "2026-12-07 00:00:00", "main": {"temp": 20}, "weather": [{"description": "clear sky"}]}
    ]
}


def make_resp(status, json_data=None, bad_json=False):
    r = Mock(status_code=status, text="")
    if bad_json:
        r.json.side_effect = ValueError("bad json")
    else:
        r.json.return_value = json_data or {}
    return r


@pytest.fixture
def client():
    return ApiClient(FAKE_KEY)


@pytest.fixture(autouse=True)
def no_sleep():
    with patch("forward_deployee.weather_client.time.sleep"):
        yield


# ---------- valid input returns clean, typed data ----------

def test_current_weather_returns_typed_dict(client):
    with patch.object(client.session, "get", return_value=make_resp(200, WEATHER_JSON)):
        result = client.get_current_weather("Hanoi")
    assert result == {
        "city": "Hanoi", "country": "VN", "temp": 25.0,
        "feels_like": 27.5, "humidity": 80, "description": "light rain",
        "units": "metric",
    }
    assert isinstance(result["temp"], float)
    assert isinstance(result["humidity"], int)


def test_forecast_returns_list_of_dicts(client):
    with patch.object(client.session, "get", return_value=make_resp(200, FORECAST_JSON)):
        result = client.get_forecast("Hanoi", days=1)
    assert result == [{"time": "2026-12-07 00:00:00", "temp": 20.0, "description": "clear sky"}]


# ---------- invalid input raises ApiClientError ----------

def test_missing_key_raises():
    with pytest.raises(ApiClientError, match="Missing API key"):
        ApiClient(None)


def test_invalid_city_raises(client):
    with patch.object(client.session, "get", return_value=make_resp(404)):
        with pytest.raises(ApiClientError, match="City not found"):
            client.get_current_weather("Nowhere")


def test_empty_city_raises(client):
    with pytest.raises(ApiClientError, match="non-empty"):
        client.get_current_weather("   ")


def test_bad_key_raises(client):
    with patch.object(client.session, "get", return_value=make_resp(401)):
        with pytest.raises(ApiClientError, match="Invalid API key"):
            client.get_current_weather("Hanoi")


def test_invalid_days_raises(client):
    with pytest.raises(ApiClientError, match="days"):
        client.get_forecast("Hanoi", days=10)


def test_bad_json_raises(client):
    with patch.object(client.session, "get", return_value=make_resp(200, bad_json=True)):
        with pytest.raises(ApiClientError, match="not valid JSON"):
            client.get_current_weather("Hanoi")


def test_unexpected_format_raises(client):
    with patch.object(client.session, "get", return_value=make_resp(200, {"oops": 1})):
        with pytest.raises(ApiClientError, match="Unexpected response format"):
            client.get_current_weather("Hanoi")


# ---------- retries ----------

def test_retries_on_timeout(client):
    with patch.object(client.session, "get", side_effect=requests.Timeout) as mock_get:
        with pytest.raises(ApiClientError, match="Network error"):
            client.get_current_weather("Hanoi")
    assert mock_get.call_count == 3


def test_retries_on_5xx_then_succeeds(client):
    responses = [make_resp(503), make_resp(200, WEATHER_JSON)]
    with patch.object(client.session, "get", side_effect=responses) as mock_get:
        assert client.get_current_weather("Hanoi")["city"] == "Hanoi"
    assert mock_get.call_count == 2


def test_no_retry_on_4xx(client):
    with patch.object(client.session, "get", return_value=make_resp(404)) as mock_get:
        with pytest.raises(ApiClientError):
            client.get_current_weather("Nowhere")
    assert mock_get.call_count == 1


# ---------- API key never leaks into error messages ----------

def test_network_error_does_not_leak_key(client):
    err = requests.ConnectionError(f"Max retries exceeded with url: /weather?appid={FAKE_KEY}")
    with patch.object(client.session, "get", side_effect=err):
        with pytest.raises(ApiClientError) as exc_info:
            client.get_current_weather("Hanoi")
    assert FAKE_KEY not in str(exc_info.value)
    assert exc_info.value.__cause__ is None


# ---------- caching (stretch goal) ----------

def test_repeated_request_uses_cache(client):
    with patch.object(client.session, "get", return_value=make_resp(200, WEATHER_JSON)) as mock_get:
        client.get_current_weather("Hanoi")
        client.get_current_weather("Hanoi")
    assert mock_get.call_count == 1


def test_cache_expires():
    client = ApiClient(FAKE_KEY, cache_ttl=300)
    with patch.object(client.session, "get", return_value=make_resp(200, WEATHER_JSON)) as mock_get, \
         patch("forward_deployee.weather_client.time.monotonic", side_effect=[0, 301, 301]):
        client.get_current_weather("Hanoi")
        client.get_current_weather("Hanoi")
    assert mock_get.call_count == 2


def test_different_cities_cached_separately(client):
    with patch.object(client.session, "get", return_value=make_resp(200, WEATHER_JSON)) as mock_get:
        client.get_current_weather("Hanoi")
        client.get_current_weather("Paris")
    assert mock_get.call_count == 2


# ---------- units and cache control (Week 2) ----------

def test_default_units_is_metric(client):
    with patch.object(client.session, "get", return_value=make_resp(200, WEATHER_JSON)) as mock_get:
        client.get_current_weather("Hanoi")
    assert mock_get.call_args.kwargs["params"]["units"] == "metric"
    assert client.unit_symbol == "°C"


def test_imperial_units_sent_to_api():
    client = ApiClient(FAKE_KEY, units="imperial")
    with patch.object(client.session, "get", return_value=make_resp(200, WEATHER_JSON)) as mock_get:
        result = client.get_current_weather("Hanoi")
    assert mock_get.call_args.kwargs["params"]["units"] == "imperial"
    assert result["units"] == "imperial"
    assert client.unit_symbol == "°F"


def test_invalid_units_raises():
    with pytest.raises(ApiClientError, match="Invalid units 'kelvin'"):
        ApiClient(FAKE_KEY, units="kelvin")


def test_clear_cache_forces_refetch(client):
    with patch.object(client.session, "get", return_value=make_resp(200, WEATHER_JSON)) as mock_get:
        client.get_current_weather("Hanoi")
        client.clear_cache()
        client.get_current_weather("Hanoi")
    assert mock_get.call_count == 2
    