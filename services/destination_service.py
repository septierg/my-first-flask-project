
import json
import logging
from pathlib import Path

import requests

from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models.destination import Destination


logger = logging.getLogger(__name__)

# Get the project directory.
BASE_DIR = Path(__file__).resolve().parent.parent

# Define the JSON fallback file.
DATA_FILE = BASE_DIR / "data" / "destinations.json"


# =====================================
# JSON FALLBACK
# =====================================

def load_destinations():
    """
    Load destinations from the JSON fallback file.
    """

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            destinations = json.load(file)

    except FileNotFoundError:
        raise FileNotFoundError(
            "The destinations.json file was not found."
        )

    except json.JSONDecodeError:
        raise ValueError(
            "The destinations.json file contains invalid JSON."
        )

    return destinations


# =====================================
# DATABASE
# =====================================

def get_destinations_from_database():
    """
    Retrieve destinations from PostgreSQL.

    Convert SQLAlchemy objects into dictionaries
    to preserve compatibility with existing templates.
    """

    destinations = Destination.query.order_by(
        Destination.id.asc()
    ).all()

    return [
        {
            "id": destination.id,
            "city": destination.city,
            "country": destination.country,
            "description": destination.description,
            "category": destination.category,
            "price": destination.price,
            "rating": destination.rating,
            "popularity": destination.popularity,
            "image": destination.image,
            "image_filename": destination.image_filename,
            "latitude": destination.latitude,
            "longitude": destination.longitude,
            "normalized_key": destination.normalized_key,
            "created_by_id": destination.created_by_id,
            
        }
        for destination in destinations
    ]


# =====================================
# WEATHER API
# =====================================

def get_weather(latitude, longitude):
    """
    Retrieve current weather from Open-Meteo.

    Skip the API request when GPS coordinates
    are missing or invalid.
    """

    # Coordinates are optional for community destinations.
    if latitude is None or longitude is None:
        return None

    try:
        latitude = float(latitude)
        longitude = float(longitude)

    except (TypeError, ValueError):
        logger.warning("Invalid GPS coordinates.")
        return None

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,weather_code",
        "timezone": "auto"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        response.raise_for_status()

        weather_data = response.json()

        current_weather = weather_data["current"]

        weather_code = current_weather["weather_code"]

        return {
            "temperature": current_weather["temperature_2m"],
            "weather_code": weather_code,
            "description": get_weather_description(weather_code),
            "time": current_weather["time"]
        }

    except requests.RequestException:
        logger.exception("Weather API request failed.")
        return None

    except (KeyError, TypeError, ValueError):
        logger.exception("Invalid weather API response.")
        return None


# =====================================
# DESTINATIONS + WEATHER
# =====================================

def get_destination_with_weather(destination_id):
    """
    Retrieve one destination from PostgreSQL.
    Use JSON as fallback if PostgreSQL is unavailable
    or contains no destinations.
    Retrieve weather only for this destination.
    """

    try:
        destinations = get_destinations_from_database()

        if not destinations:
            destinations = load_destinations()

    except SQLAlchemyError:

        db.session.rollback()

        logger.exception(
            "Unable to retrieve destination from PostgreSQL. "
            "Using JSON fallback."
        )

        destinations = load_destinations()

    destination = next(
        (
            item for item in destinations
            if item["id"] == destination_id
        ),
        None
    )

    if destination is None:
        return None

    destination["weather"] = get_weather(
        destination.get("latitude"),
        destination.get("longitude")
    )

    return destination




def get_destinations_with_weather():
    """
    PostgreSQL is the primary destination source.
    JSON is used as fallback if the database is
    unavailable or contains no destinations.

    Weather is retrieved only when coordinates exist.
    """

    try:

        destinations = get_destinations_from_database()

        if destinations:

            logger.info(
                "Loading destinations from PostgreSQL."
            )

        else:

            logger.warning(
                "PostgreSQL contains no destinations. "
                "Using JSON fallback."
            )

            destinations = load_destinations()

    except SQLAlchemyError:

        db.session.rollback()

        logger.exception(
            "Unable to retrieve destinations from PostgreSQL. "
            "Using JSON fallback."
        )

        destinations = load_destinations()

    # Enrich destinations with weather information.
    for destination in destinations:

        weather = get_weather(
            destination.get("latitude"),
            destination.get("longitude")
        )

        destination["weather"] = weather

    return destinations


# =====================================
# WEATHER DESCRIPTION
# =====================================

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

    return weather_conditions.get(
        weather_code,
        "Unknown conditions"
    )
