"""CLI: python -m forward_deployee.main [CITY]"""

import os
import sys

from dotenv import load_dotenv

from forward_deployee.weather_client import ApiClient, ApiClientError


def main() -> None:
    load_dotenv()
    city = " ".join(sys.argv[1:]) or "Hanoi"

    try:
        client = ApiClient(os.getenv("OPENWEATHER_API_KEY"))

        now = client.get_current_weather(city)
        print(f"Current weather in {now['city']}, {now['country']}")
        u = client.unit_symbol
        print(f"  {now['temp']:.1f}{u}, {now['description']}")
        print(f"  Feels like {now['feels_like']:.1f}{u}, humidity {now['humidity']}%\n")

        print("Forecast (next 2 days, 3-hour steps):")
        for f in client.get_forecast(city, days=2):
            print(f"  {f['time']}  {f['temp']:>5.1f}{u}  {f['description']}")

        # Same request again: served from cache, no extra API call
        client.get_current_weather(city)
        print("\nRepeated request served from cache.")

    except ApiClientError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
    