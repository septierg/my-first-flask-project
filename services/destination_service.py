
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
# GEOCODING API
# =====================================

def geocode_destination(city, country):
    """
    Convert a city and country into GPS coordinates
    using the Open-Meteo Geocoding API.

    Returns latitude and longitude or None
    if no reliable result is available.
    """

    if not city or not country:
        return None

    url = "https://geocoding-api.open-meteo.com/v1/search"

    params = {
        "name": f"{city.strip()}, {country.strip()}",
        "count": 10,
        "language": "en"
    }

    try:

        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        results = data.get("results", [])

        if not results:
            logger.warning(
                "No geocoding result found for %s, %s",
                city,
                country
            )
            return None

        # The country qualifier in the search narrows
        # the results to the requested country.
        result = results[0]

        latitude = result.get("latitude")
        longitude = result.get("longitude")

        if latitude is None or longitude is None:
            return None

        latitude = float(latitude)
        longitude = float(longitude)

        # Validate geographical coordinate ranges.
        if not (-90 <= latitude <= 90):
            return None

        if not (-180 <= longitude <= 180):
            return None

        logger.info(
            "Geocoding successful: %s, %s -> %s, %s",
            city,
            country,
            latitude,
            longitude
        )

        return {
            "latitude": latitude,
            "longitude": longitude
        }

    except requests.RequestException:
        logger.exception(
            "Geocoding API request failed for %s, %s",
            city,
            country
        )
        return None

    except (KeyError, TypeError, ValueError):
        logger.exception(
            "Invalid geocoding API response for %s, %s",
            city,
            country
        )
        return None



def ensure_destination_coordinates(destination):
    """
    Automatically retrieve missing GPS coordinates
    for an existing or newly created destination.

    Existing coordinates are never overwritten.
    """

    if (
        destination.latitude is not None
        and destination.longitude is not None
    ):
        return True

    coordinates = geocode_destination(
        destination.city,
        destination.country
    )

    # Do not block destination creation if geocoding fails.
    if not coordinates:
        return False

    # Fill only missing coordinates.
    if destination.latitude is None:
        destination.latitude = coordinates["latitude"]

    if destination.longitude is None:
        destination.longitude = coordinates["longitude"]

    return True


# =====================================
# DATABASE
# =====================================

def get_destinations_from_database():
    """
    Retrieve destinations from PostgreSQL.

    Convert SQLAlchemy objects into dictionaries
    to preserve compatibility with existing templates.
    """

    destinations = Destination.query.filter_by(
        status="approved"
    ).order_by(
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




#get destination with weather
def get_destinations_with_weather():
    """
    PostgreSQL is the primary destination source.
    Only approved destinations are publicly displayed.

    JSON is used as fallback only if the database
    is empty or unavailable.
    """

    try:

        # Retrieve only approved destinations.
        destinations = get_destinations_from_database()

        # Check whether PostgreSQL contains any destination,
        # including pending and rejected ones.
        total_destinations = Destination.query.count()

        if total_destinations == 0:

            logger.warning(
                "PostgreSQL contains no destinations. "
                "Using JSON fallback."
            )

            destinations = load_destinations()

        else:

            logger.info(
                "Loading approved destinations from PostgreSQL."
            )

    except SQLAlchemyError:

        db.session.rollback()

        logger.exception(
            "Unable to retrieve destinations from PostgreSQL. "
            "Using JSON fallback."
        )

        destinations = load_destinations()

    # Enrich destinations with weather information.
    for destination in destinations:

        destination["weather"] = get_weather(
            destination.get("latitude"),
            destination.get("longitude")
        )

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
