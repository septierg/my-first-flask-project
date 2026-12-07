import json
from pathlib import Path
import requests


# Get the project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Define the JSON file path
DATA_FILE = BASE_DIR / 'data' / 'destinations.json'

# Load destinations from Computer to JSON and handling error at the same time
def load_destinations():

    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as file:
            destinations = json.load(file)

    except FileNotFoundError:
        raise FileNotFoundError("The destinations.json file was not found.")

    except json.JSONDecodeError:
        raise ValueError("The destinations.json file contains invalid JSON.")

    return destinations


#API CALL to get the weather 
def get_weather(latitude, longitude):

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,weather_code",
        "timezone": "auto"
    }

    try:
        response = requests.get(url, params=params, timeout=10)

        # Check if the HTTP request was successful
        response.raise_for_status()

        # Convert API response into a Python dictionary
        # Read JSON from HTTP Server
        weather_data = response.json()

        return {
            "temperature": weather_data["current"]["temperature_2m"],
            "weather_code": weather_data["current"]["weather_code"],
            "description": get_weather_description(
                weather_data["current"]["weather_code"]
            ),
            "time": weather_data["current"]["time"]
        }

    except requests.RequestException as error:
        print(f"Weather API request failed: {error}")
        return None

    except (KeyError, TypeError, ValueError) as error:
        print(f"Invalid weather API response: {error}")
        return None
    

def get_destinations_with_weather():

    destinations = load_destinations()

    for destination in destinations:

        weather = get_weather(
            destination['latitude'],
            destination['longitude']
        )

        destination['weather'] = weather

    return destinations

def get_weather_description(weather_code):

    weather_conditions = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snow",
        73: "Moderate snow",
        75: "Heavy snow",
        80: "Slight rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        95: "Thunderstorm"
    }

    return weather_conditions.get(weather_code, "Unknown conditions")