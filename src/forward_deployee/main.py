import os
import sys
from dotenv import load_dotenv
from weather_client import ApiClient, ApiClientError


def main():
    load_dotenv()
    city = sys.argv[1] if len(sys.argv) > 1 else "Hanoi"

    try:
        client = ApiClient(os.getenv("OPENWEATHER_API_KEY"))

        now = client.get_current_weather(city)
        print(f"{now['city']}, {now['country']}: {now['temp_c']}°C, {now['description']}")
        print(f"Cảm giác như {now['feels_like_c']}°C, độ ẩm {now['humidity']}%\n")

        print("Dự báo:")
        for f in client.get_forecast(city, days=2):
            print(f"  {f['time']}  {f['temp_c']:>5}°C  {f['description']}")

    except ApiClientError as e:
        print(f"Lỗi: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()