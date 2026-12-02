import time
import requests


class ApiClientError(Exception):
    """Lỗi duy nhất mà client ném ra cho người dùng."""


class ApiClient:
    BASE_URL = "https://api.openweathermap.org/data/2.5"
    RETRIES = 2
    RETRY_DELAY = 1  # giây
    TIMEOUT = 10

    def __init__(self, api_key: str):
        if not api_key:
            raise ApiClientError("Thiếu API key. Kiểm tra file .env.")
        self.api_key = api_key
        self.session = requests.Session()

    def _get(self, path: str, params: dict) -> dict:
        params = {**params, "appid": self.api_key, "units": "metric"}
        url = f"{self.BASE_URL}/{path}"

        for attempt in range(self.RETRIES + 1):
            try:
                resp = self.session.get(url, params=params, timeout=self.TIMEOUT)
            except (requests.Timeout, requests.ConnectionError) as e:
                if attempt < self.RETRIES:
                    time.sleep(self.RETRY_DELAY)
                    continue
                raise ApiClientError(f"Lỗi mạng sau {self.RETRIES + 1} lần thử: {e}") from e

            # Lỗi tạm thời phía server: thử lại
            if resp.status_code >= 500 and attempt < self.RETRIES:
                time.sleep(self.RETRY_DELAY)
                continue

            if resp.status_code == 401:
                raise ApiClientError("API key không hợp lệ hoặc chưa được kích hoạt.")
            if resp.status_code == 404:
                raise ApiClientError(f"Không tìm thấy: {params.get('q')}")
            if resp.status_code != 200:
                raise ApiClientError(f"HTTP {resp.status_code}: {resp.text[:200]}")

            try:
                return resp.json()
            except ValueError as e:
                raise ApiClientError("Response không phải JSON hợp lệ.") from e

        raise ApiClientError("Hết số lần thử.")  # phòng hờ, thường không tới đây

    def get_current_weather(self, city: str) -> dict:
        data = self._get("weather", {"q": city})
        return {
            "city": data["name"],
            "country": data["sys"]["country"],
            "temp_c": data["main"]["temp"],
            "feels_like_c": data["main"]["feels_like"],
            "humidity": data["main"]["humidity"],
            "description": data["weather"][0]["description"],
        }

    def get_forecast(self, city: str, days: int = 3) -> list[dict]:
        if not 1 <= days <= 5:
            raise ApiClientError("days phải nằm trong khoảng 1–5.")
        # 8 điểm dữ liệu 3 giờ = 1 ngày
        data = self._get("forecast", {"q": city, "cnt": days * 8})
        return [
            {
                "time": item["dt_txt"],
                "temp_c": item["main"]["temp"],
                "description": item["weather"][0]["description"],
            }
            for item in data["list"]
        ]