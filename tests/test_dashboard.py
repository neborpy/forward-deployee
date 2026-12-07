from forward_deployee.dashboard import fetch_rows
from forward_deployee.weather_client import ApiClientError


class FakeClient:
    """Stands in for ApiClient: no network, predictable results."""

    def __init__(self, bad_cities=(), crash_cities=()):
        self.bad_cities = set(bad_cities)
        self.crash_cities = set(crash_cities)
        self.calls = []

    def get_current_weather(self, city):
        self.calls.append(city)
        if city in self.bad_cities:
            raise ApiClientError(f"City not found: '{city}'.")
        if city in self.crash_cities:
            raise RuntimeError("secret details that must not be shown")
        return {"city": city, "country": "XX", "temp": 20.0, "feels_like": 19.0,
                "humidity": 50, "description": "clear sky", "units": "metric"}


def items(*cities):
    return [{"city": c, "label": f"{c} label", "alert_temp_above": None,
             "alert_temp_below": None} for c in cities]


def test_all_items_ok():
    rows = fetch_rows(FakeClient(), items("Hanoi", "London"))
    assert [r["ok"] for r in rows] == [True, True]
    assert rows[0]["label"] == "Hanoi label"
    assert rows[0]["data"]["temp"] == 20.0


def test_one_bad_item_does_not_break_the_others():
    rows = fetch_rows(FakeClient(bad_cities={"Singaporee"}), items("Hanoi", "Singaporee", "Tokyo"))
    assert [r["ok"] for r in rows] == [True, False, True]
    assert rows[1]["error"] == "City not found: 'Singaporee'."
    assert "data" not in rows[1]


def test_rows_keep_config_order():
    rows = fetch_rows(FakeClient(bad_cities={"B"}), items("C", "B", "A"))
    assert [r["city"] for r in rows] == ["C", "B", "A"]


def test_every_item_is_fetched_once():
    client = FakeClient(bad_cities={"B"})
    fetch_rows(client, items("A", "B", "C"))
    assert client.calls == ["A", "B", "C"]


def test_unexpected_exception_is_contained_and_not_leaked():
    rows = fetch_rows(FakeClient(crash_cities={"Hanoi"}), items("Hanoi", "London"))
    assert rows[0] == {"label": "Hanoi label", "city": "Hanoi", "ok": False,
                       "error": "Unexpected error (RuntimeError)."}
    assert rows[1]["ok"] is True


def test_all_items_failing_still_returns_rows():
    rows = fetch_rows(FakeClient(bad_cities={"A", "B"}), items("A", "B"))
    assert len(rows) == 2 and not any(r["ok"] for r in rows)


def test_empty_items_returns_empty_list():
    assert fetch_rows(FakeClient(), []) == []


# ---------- freshness helpers (Step 8) ----------

from datetime import datetime, timedelta

from forward_deployee.dashboard import format_age, is_stale

T0 = datetime(2026, 12, 6, 9, 0, 0)


def test_no_data_yet_is_stale():
    assert is_stale(None, T0, 10)


def test_fresh_data_is_not_stale():
    assert not is_stale(T0, T0 + timedelta(minutes=9, seconds=59), 10)


def test_data_older_than_interval_is_stale():
    assert is_stale(T0, T0 + timedelta(minutes=10), 10)


def test_format_age():
    assert format_age(T0, T0 + timedelta(seconds=30)) == "just now"
    assert format_age(T0, T0 + timedelta(minutes=3, seconds=10)) == "3 min ago"
    assert format_age(T0, T0 + timedelta(hours=2, minutes=5)) == "2 h ago"
    assert format_age(T0, T0 - timedelta(seconds=5)) == "just now"   # clock skew safe


# ---------- alerts (Step 9) ----------

from forward_deployee.dashboard import check_alert


def alert_item(above=None, below=None):
    return {"city": "X", "label": "X", "alert_temp_above": above, "alert_temp_below": below}


def test_no_thresholds_means_no_alert():
    assert check_alert(50.0, alert_item()) is None


def test_heat_alert_above_threshold():
    assert check_alert(36.4, alert_item(above=35)) == {"kind": "heat", "threshold": 35}


def test_cold_alert_below_threshold():
    assert check_alert(-1.5, alert_item(below=0)) == {"kind": "cold", "threshold": 0}


def test_exactly_at_threshold_is_not_an_alert():
    assert check_alert(35.0, alert_item(above=35)) is None
    assert check_alert(0.0, alert_item(below=0)) is None


def test_within_range_with_both_thresholds():
    assert check_alert(20.0, alert_item(above=35, below=0)) is None


def test_fetch_rows_attaches_alerts():
    class HotClient(FakeClient):
        def get_current_weather(self, city):
            data = super().get_current_weather(city)
            data["temp"] = {"Hot": 40.0, "Cold": -5.0}.get(city, 20.0)
            return data

    items_ = [
        {"city": "Hot", "label": "Hot", "alert_temp_above": 35, "alert_temp_below": None},
        {"city": "Cold", "label": "Cold", "alert_temp_above": None, "alert_temp_below": 0},
        {"city": "Mild", "label": "Mild", "alert_temp_above": 35, "alert_temp_below": 0},
        {"city": "Bad", "label": "Bad", "alert_temp_above": 35, "alert_temp_below": None},
    ]
    rows = fetch_rows(HotClient(bad_cities={"Bad"}), items_)
    assert rows[0]["alert"] == {"kind": "heat", "threshold": 35}
    assert rows[1]["alert"] == {"kind": "cold", "threshold": 0}
    assert rows[2]["alert"] is None
    assert "alert" not in rows[3]          # failed rows have an error, not an alert
    